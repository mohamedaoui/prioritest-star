package demo.build;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import demo.build.cache.ArtifactCache;
import demo.build.cache.CacheKey;
import demo.build.events.BuildEvent;
import demo.build.events.BuildListener;
import demo.build.model.Pipeline;
import demo.build.model.Stage;
import demo.build.model.StageResult;
import demo.build.model.StageStatus;
import demo.build.process.CommandLine;
import demo.build.process.ProcessRunner;
import demo.build.util.FileUtils;
import demo.build.util.Hashing;

/**
 * Ordonnance et exécute les étapes d'un pipeline de build : tri topologique des dépendances, exécution parallèle,
 * cache des artefacts, reprises sur échec, délais d'expiration, nettoyage et notification des écouteurs.
 */
public class PipelineScheduler extends AbstractScheduler implements BuildListener {
    public static final int DEFAULT_RETRIES = 2;
    private static final long DEFAULT_TIMEOUT_MS = 10 * 60 * 1000L;

    protected Pipeline pipeline;
    protected ArtifactCache cache;
    protected ProcessRunner runner;
    private ExecutorService executor;
    private final Map<String, StageResult> results = new HashMap<>();
    private final Map<String, Integer> attempts = new HashMap<>();
    private final List<BuildListener> listeners = new ArrayList<>();
    private final Set<String> skipped = new HashSet<>();
    private File workDir;
    private int maxParallel;
    private long timeoutMs = DEFAULT_TIMEOUT_MS;
    private boolean failFast = true;
    private boolean dryRun;
    private boolean verbose;
    public String lastError;

    public PipelineScheduler(Pipeline pipeline, ArtifactCache cache, ProcessRunner runner, File workDir, int maxParallel) {
        this.pipeline = pipeline;
        this.cache = cache;
        this.runner = runner;
        this.workDir = workDir;
        this.maxParallel = Math.max(1, maxParallel);
    }

    public void addListener(BuildListener l) { listeners.add(l); }
    public void removeListener(BuildListener l) { listeners.remove(l); }
    public void setFailFast(boolean failFast) { this.failFast = failFast; }
    public void setDryRun(boolean dryRun) { this.dryRun = dryRun; }
    public void setVerbose(boolean verbose) { this.verbose = verbose; }
    public void setTimeout(long ms) { if (ms > 0) { this.timeoutMs = ms; } }
    public Map<String, StageResult> getResults() { return Collections.unmodifiableMap(results); }

    /** Exécute tout le pipeline ; renvoie vrai si toutes les étapes ont réussi ou ont été sautées. */
    public boolean run() {
        List<Stage> order;
        try {
            order = topologicalOrder(pipeline.getStages());
        } catch (IllegalStateException cycle) {
            lastError = cycle.getMessage();
            fire(new BuildEvent(BuildEvent.Type.PIPELINE_FAILED, null, lastError));
            return false;
        }
        executor = Executors.newFixedThreadPool(maxParallel);
        fire(new BuildEvent(BuildEvent.Type.PIPELINE_STARTED, null, pipeline.getName()));
        boolean ok = true;
        try {
            List<List<Stage>> waves = waves(order);
            for (int w = 0; w < waves.size() && (ok || !failFast); w++) {
                List<Future<StageResult>> futures = new ArrayList<>();
                for (Stage s : waves.get(w)) {
                    if (shouldSkip(s)) {
                        skipped.add(s.getName());
                        results.put(s.getName(), StageResult.skipped(s));
                        continue;
                    }
                    futures.add(executor.submit(() -> runWithRetries(s)));
                }
                for (Future<StageResult> f : futures) {
                    StageResult r;
                    try {
                        r = f.get(timeoutMs, TimeUnit.MILLISECONDS);
                    } catch (TimeoutException te) {
                        f.cancel(true);
                        r = StageResult.failed(null, "timeout after " + timeoutMs + " ms");
                    } catch (InterruptedException ie) {
                        Thread.currentThread().interrupt();
                        r = StageResult.failed(null, "interrupted");
                    } catch (Exception e) {
                        r = StageResult.failed(null, e.getMessage());
                    }
                    if (r.getStage() != null) {
                        results.put(r.getStage().getName(), r);
                    }
                    if (r.getStatus() == StageStatus.FAILED) {
                        ok = false;
                        lastError = r.getMessage();
                        if (failFast) {
                            cancelAll(futures);
                            break;
                        }
                    }
                }
            }
        } finally {
            executor.shutdownNow();
            cleanup();
        }
        fire(new BuildEvent(ok ? BuildEvent.Type.PIPELINE_SUCCEEDED : BuildEvent.Type.PIPELINE_FAILED, null, lastError));
        return ok;
    }

    private StageResult runWithRetries(Stage s) {
        int max = s.getRetries() >= 0 ? s.getRetries() : DEFAULT_RETRIES;
        StageResult last = null;
        for (int attempt = 0; attempt <= max; attempt++) {
            attempts.merge(s.getName(), 1, Integer::sum);
            last = runOnce(s);
            if (last.getStatus() == StageStatus.SUCCEEDED || last.getStatus() == StageStatus.CACHED) {
                return last;
            }
            if (!isRetryable(last)) {
                return last;
            }
            if (verbose) {
                fire(new BuildEvent(BuildEvent.Type.STAGE_RETRY, s, "attempt " + (attempt + 2) + "/" + (max + 1)));
            }
            sleepQuietly(backoff(attempt));
        }
        return last;
    }

    private StageResult runOnce(Stage s) {
        fire(new BuildEvent(BuildEvent.Type.STAGE_STARTED, s, null));
        CacheKey key = null;
        try {
            key = cacheKey(s);
            if (key != null && cache != null && cache.contains(key)) {
                cache.restore(key, new File(workDir, s.getOutputDir()));
                fire(new BuildEvent(BuildEvent.Type.STAGE_CACHED, s, key.toString()));
                return StageResult.cached(s);
            }
            if (dryRun) {
                return StageResult.succeeded(s, "dry run");
            }
            CommandLine cmd = s.getCommand().resolve(environment(s));
            int code;
            switch (s.getKind()) {
                case SHELL:
                    code = runner.run(cmd, workDir, timeoutMs);
                    break;
                case JAVA:
                    code = runner.runJava(cmd, s.getClasspath(), workDir, timeoutMs);
                    break;
                case DOCKER:
                    if (!runner.isDockerAvailable()) {
                        return StageResult.failed(s, "docker not available");
                    }
                    code = runner.runDocker(s.getImage(), cmd, workDir, timeoutMs);
                    break;
                default:
                    return StageResult.failed(s, "unknown stage kind " + s.getKind());
            }
            if (code != 0) {
                return StageResult.failed(s, "exit code " + code);
            }
            if (key != null && cache != null && s.isCacheable()) {
                cache.store(key, new File(workDir, s.getOutputDir()));
            }
            fire(new BuildEvent(BuildEvent.Type.STAGE_SUCCEEDED, s, null));
            return StageResult.succeeded(s, null);
        } catch (IOException io) {
            fire(new BuildEvent(BuildEvent.Type.STAGE_FAILED, s, io.getMessage()));
            return StageResult.failed(s, "I/O error: " + io.getMessage());
        } catch (RuntimeException re) {
            fire(new BuildEvent(BuildEvent.Type.STAGE_FAILED, s, re.toString()));
            return StageResult.failed(s, re.toString());
        }
    }

    private CacheKey cacheKey(Stage s) throws IOException {
        if (!s.isCacheable()) {
            return null;
        }
        Hashing h = Hashing.sha256();
        h.update(s.getName()).update(s.getCommand().toString());
        for (String input : s.getInputs()) {
            File f = new File(workDir, input);
            if (f.isDirectory()) {
                for (File child : FileUtils.listRecursively(f)) {
                    try (InputStream in = FileUtils.open(child)) {
                        h.update(child.getPath()).update(in);
                    }
                }
            } else if (f.exists()) {
                try (InputStream in = FileUtils.open(f)) {
                    h.update(in);
                }
            } else if (!s.isOptionalInput(input)) {
                throw new IOException("missing input " + input);
            }
        }
        for (String dep : s.getDependencies()) {
            StageResult r = results.get(dep);
            if (r != null && r.getOutputHash() != null) {
                h.update(r.getOutputHash());
            }
        }
        return new CacheKey(h.digest());
    }

    private Map<String, String> environment(Stage s) {
        Map<String, String> env = new HashMap<>(pipeline.getEnvironment());
        env.putAll(s.getEnvironment());
        env.put("STAGE", s.getName());
        env.put("WORKDIR", workDir.getAbsolutePath());
        for (String dep : s.getDependencies()) {
            StageResult r = results.get(dep);
            if (r != null && r.getOutputDir() != null) {
                env.put("DEP_" + dep.toUpperCase().replace('-', '_'), r.getOutputDir());
            }
        }
        return env;
    }

    private boolean shouldSkip(Stage s) {
        if (s.getCondition() != null && !s.getCondition().evaluate(pipeline.getEnvironment())) {
            return true;
        }
        for (String dep : s.getDependencies()) {
            StageResult r = results.get(dep);
            if (r == null || r.getStatus() == StageStatus.FAILED) {
                return !s.isAlwaysRun();
            }
            if (skipped.contains(dep) && s.isSkipIfDependencySkipped()) {
                return true;
            }
        }
        return false;
    }

    private boolean isRetryable(StageResult r) {
        String m = r.getMessage();
        if (m == null) {
            return true;
        }
        return m.startsWith("I/O error") || m.contains("timeout") || m.contains("connection reset");
    }

    private long backoff(int attempt) {
        long base = 500L;
        for (int i = 0; i < attempt; i++) {
            base *= 2;
            if (base > 30_000L) {
                return 30_000L;
            }
        }
        return base;
    }

    static List<Stage> topologicalOrder(List<Stage> stages) {
        Map<String, Stage> byName = new HashMap<>();
        Map<String, Integer> indegree = new HashMap<>();
        for (Stage s : stages) {
            byName.put(s.getName(), s);
            indegree.put(s.getName(), 0);
        }
        for (Stage s : stages) {
            for (String d : s.getDependencies()) {
                if (!byName.containsKey(d)) {
                    throw new IllegalStateException("unknown dependency " + d + " of " + s.getName());
                }
                indegree.merge(s.getName(), 1, Integer::sum);
            }
        }
        Deque<Stage> ready = new ArrayDeque<>();
        for (Stage s : stages) {
            if (indegree.get(s.getName()) == 0) {
                ready.add(s);
            }
        }
        List<Stage> order = new ArrayList<>();
        while (!ready.isEmpty()) {
            Stage s = ready.poll();
            order.add(s);
            for (Stage other : stages) {
                if (other.getDependencies().contains(s.getName())) {
                    int left = indegree.merge(other.getName(), -1, Integer::sum);
                    if (left == 0) {
                        ready.add(other);
                    }
                }
            }
        }
        if (order.size() != stages.size()) {
            throw new IllegalStateException("dependency cycle in pipeline");
        }
        return order;
    }

    private List<List<Stage>> waves(List<Stage> order) {
        Map<String, Integer> level = new HashMap<>();
        int max = 0;
        for (Stage s : order) {
            int l = 0;
            for (String d : s.getDependencies()) {
                l = Math.max(l, level.getOrDefault(d, 0) + 1);
            }
            level.put(s.getName(), l);
            max = Math.max(max, l);
        }
        List<List<Stage>> waves = new ArrayList<>();
        for (int i = 0; i <= max; i++) {
            waves.add(new ArrayList<>());
        }
        for (Stage s : order) {
            waves.get(level.get(s.getName())).add(s);
        }
        return waves;
    }

    private void cancelAll(List<Future<StageResult>> futures) {
        for (Future<StageResult> f : futures) {
            if (!f.isDone()) {
                f.cancel(true);
            }
        }
    }

    private void cleanup() {
        for (Stage s : pipeline.getStages()) {
            if (s.isTemporary() && !verbose) {
                try {
                    FileUtils.deleteRecursively(new File(workDir, s.getOutputDir()));
                } catch (IOException ignored) {
                    // best effort
                }
            }
        }
    }

    private void sleepQuietly(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    private void fire(BuildEvent e) {
        for (BuildListener l : new ArrayList<>(listeners)) {
            try {
                l.onEvent(e);
            } catch (RuntimeException ignored) {
                // a faulty listener must not stop the build
            }
        }
    }

    @Override
    public void onEvent(BuildEvent e) {
        if (e.getType() == BuildEvent.Type.PIPELINE_FAILED && e.getMessage() != null) {
            lastError = e.getMessage();
        }
    }
}
