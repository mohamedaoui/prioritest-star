package demo.report;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Écrit un rapport CSV (une ligne par élève) avec une ligne de moyennes à la fin. */
public class CsvReportWriter {
    private final char separator;
    private final List<String> columns = new ArrayList<>();
    private final List<Map<String, Double>> rows = new ArrayList<>();
    private ReportFormatter formatter;

    public CsvReportWriter(char separator, ReportFormatter formatter) {
        this.separator = separator;
        this.formatter = formatter;
    }

    public void addColumn(String name) {
        if (name == null || name.isEmpty()) {
            throw new IllegalArgumentException("column name is empty");
        }
        if (!columns.contains(name)) {
            columns.add(name);
        }
    }

    public void addRow(Map<String, Double> values) {
        Map<String, Double> row = new LinkedHashMap<>();
        for (String c : columns) {
            Double v = values.get(c);
            row.put(c, v == null ? Double.NaN : v);
        }
        rows.add(row);
    }

    public double average(String column) {
        double sum = 0;
        int n = 0;
        for (Map<String, Double> r : rows) {
            Double v = r.get(column);
            if (v != null && !v.isNaN()) {
                sum += v;
                n++;
            }
        }
        return n == 0 ? Double.NaN : sum / n;
    }

    public void write(Path target) throws IOException {
        try (BufferedWriter out = Files.newBufferedWriter(target)) {
            out.write(String.join(String.valueOf(separator), columns));
            out.newLine();
            for (Map<String, Double> r : rows) {
                out.write(line(r));
                out.newLine();
            }
            Map<String, Double> avg = new LinkedHashMap<>();
            for (String c : columns) {
                avg.put(c, average(c));
            }
            out.write(line(avg));
            out.newLine();
        }
    }

    private String line(Map<String, Double> r) {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < columns.size(); i++) {
            if (i > 0) {
                sb.append(separator);
            }
            Double v = r.get(columns.get(i));
            sb.append(v == null || v.isNaN() ? "" : formatter.format(v));
        }
        return sb.toString();
    }

    public int size() {
        return rows.size();
    }

    public void clear() {
        rows.clear();
    }
}
