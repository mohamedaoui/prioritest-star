const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const md = require("react-icons/md");
const { applyTheme } = require("/root/.claude/skills/synced/9724656e-2c8e-4e05-ad24-1bc55a110610_86c1b1da-8d22-4449-aed6-ee27feaaadc6/pptx/scripts/apply_theme.js");

const THEME = {
  name: "PRIORITEST-STAR",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "14213D", lt1: "FFFFFF", dk2: "4A5568", lt2: "F1F3F7",
    accent1: "C8601F", accent2: "2F6FB0", accent3: "8A94A6", accent4: "2E8B57", accent5: "B23A3A", accent6: "E9B44C",
    hlink: "2F6FB0", folHlink: "6D5BA8",
  },
};
const HEX = THEME.colors;
const OUT = "PRIORITEST-STAR - Avancement et experimentation.pptx";

async function icon(Comp, color, size = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(Comp, { color: "#" + color, size: String(size) }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
  pres.title = "PRIORITEST-STAR — avancement après relecture";
  pres.author = "Ayman El Garnaoui";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;
  const W = 13.333;

  // ---------------------------------------------------------------- layouts
  pres.defineSlideMaster({
    title: "TITRE",
    background: { color: C.text1 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 11.7, h: 1.9, fontSize: 40, bold: true, color: C.background1, valign: "bottom", align: "left" }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.15, w: 11.7, h: 1.6, fontSize: 18, color: C.background2, valign: "top" }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENU",
    background: { color: C.background1 },
    margin: [0.5, 0.6, 0.6, 0.6],
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.9, fontSize: 32, bold: true, color: C.text1, valign: "middle" }, text: "" } },
      { text: { text: "PRIORITEST-STAR · avancement après relecture", options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: C.accent3, isTextBox: true } } },
    ],
    slideNumber: { x: 12.2, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: C.accent3, align: "right" },
  });

  const card = (s, x, y, w, h, name, fill = C.background2) =>
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.12, objectName: name });
  const txt = (s, t, o) => s.addText(t, { isTextBox: true, margin: 0, color: C.text1, fontSize: 15, ...o });
  const iconCircle = async (s, Comp, x, y, d, fill, name) => {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill }, objectName: name + " (cercle)" });
    s.addImage({ data: await icon(Comp, "FFFFFF"), x: x + d * 0.22, y: y + d * 0.22, w: d * 0.56, h: d * 0.56, objectName: name });
  };
  const chartText = { catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt", titleFontFace: "+mn-lt" };

  // ---------------------------------------------------------------- 1. titre
  pres.addSection({ title: "Introduction" });
  let s = pres.addSlide({ masterName: "TITRE", sectionTitle: "Introduction" });
  s.addText("PRIORITEST-STAR : avancement après relecture", { placeholder: "title" });
  s.addText([
    { text: "Corrections, pistes d'amélioration, expérimentation et validation", options: { breakLine: true } },
    { text: "Ayman El Garnaoui · EMSI Marrakech, Data & IA · encadrante : Dr Oumayma Ouedrhiri · 20/12/2026", options: { fontSize: 14 } },
  ], { placeholder: "body" });
  s.addNotes("Je présente l'avancement depuis votre retour du 11/12. Il y a trois parties : les corrections, les trois pistes prioritaires, puis les points complémentaires.");

  // ---------------------------------------------------------------- 2. résumé
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Introduction" });
  s.addText("En bref : tout est fait, et les pistes n'aident pas partout", { placeholder: "title" });
  const stats = [
    ["4 / 4", "corrections faites", "POI, conversion CK, modèle de l'application, sans Xalan ni Log4j"],
    ["3", "pistes testées sur 8 projets", "mêmes entrées pour la fusion et les références, choix sur la validation"],
    ["+0,073", "AP sur Camel", "fusion et LR avec les trois pistes (p < 0,001) ; aucun gain sur Ant"],
    ["55,5 %", "des défauts à 20 % des LOC", "par simple tri des plus petites classes (ManualUp), autant que le meilleur modèle"],
  ];
  stats.forEach(([big, lab, sub], i) => {
    const x = 0.6 + i * 3.08;
    card(s, x, 1.6, 2.85, 4.6, "Chiffre " + (i + 1));
    txt(s, big, { x: x + 0.25, y: 1.95, w: 2.4, h: 1.1, fontSize: 44, bold: true, color: C.accent1, fontFace: THEME.headFontFace });
    txt(s, lab, { x: x + 0.25, y: 3.15, w: 2.4, h: 0.8, fontSize: 17, bold: true });
    txt(s, sub, { x: x + 0.25, y: 4.05, w: 2.4, h: 1.9, fontSize: 14, color: C.text2, valign: "top" });
  });
  s.addNotes("Les quatre corrections sont faites et les trois pistes ont été testées sur huit projets. Elles aident sur Camel, mais pas sur Ant. Et sous budget, trier par taille fait aussi bien que le meilleur modèle.");

  // ---------------------------------------------------------------- 3. corrections
  pres.addSection({ title: "Corrections" });
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Corrections" });
  s.addText("Les quatre corrections demandées sont faites", { placeholder: "title" });
  const hdr = (t) => ({ text: t, options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk1 } } });
  const rows = [
    [hdr("Demande"), hdr("Ce qui a été fait"), hdr("Résultat")],
    ["POI 3.0 compté parmi les projets réservés", "H1 à H4 refaits sur les 5 autres projets, signalé dans le rapport", "Conclusions inchangées ; apport de Git à ExtraTrees renforcé (+0,045)"],
    ["Conversion CK ajustée sur Ant 1.7 (test)", "Ajustée sur Ant 1.6, AUC recalculée sur 1.7", "AUC 0,817 avec CK contre 0,805 avec PROMISE"],
    ["« Analyser du code » : LR du test aléatoire", "LR entraînée sur Ant 1.3–1.6 (test temporel)", "81,1 % d'accuracy, AUC 0,800 sur Ant 1.7"],
    ["Xalan 2.7 et Log4j 1.2 (> 90 % défectueuses)", "Étape 5 recalculée sans eux, en plus des résultats actuels", "H3 reste positive ; H4 n'est plus significative"],
  ];
  s.addTable(rows, { x: 0.6, y: 1.55, w: 12.1, colW: [3.6, 4.3, 4.2], fontFace: THEME.bodyFontFace, fontSize: 15, color: HEX.dk1,
    border: { type: "solid", pt: 0.75, color: "D5D9E0" }, fill: { color: HEX.lt1 }, rowH: 0.9, valign: "middle", margin: 0.1 });
  s.addNotes("Chaque demande a été traitée et chiffrée. Le point important : Ant 1.7 et POI 3.0 ne servent plus à aucun choix.");

  // ---------------------------------------------------------------- 4. étape 5 avec / sans POI
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Corrections" });
  s.addText("Sans POI, l'apport de Git se renforce", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [
    { name: "6 projets (protocole)", labels: ["H1 ET3 > LR (AP)", "H2 ET3 > LR (R@20)", "H3a ET3 > ET (AP)", "H3b ET3 > ET (R@20)", "H4 Fusion > ET3"], values: [-0.006, 0.003, 0.025, 0.030, 0.012] },
    { name: "5 projets, sans POI", labels: ["H1 ET3 > LR (AP)", "H2 ET3 > LR (R@20)", "H3a ET3 > ET (AP)", "H3b ET3 > ET (R@20)", "H4 Fusion > ET3"], values: [0.008, 0.004, 0.045, 0.038, 0.020] },
  ], { x: 0.6, y: 1.5, w: 8.1, h: 5.2, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent3, HEX.accent1],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "+0.000;-0.000", dataLabelFontSize: 11, dataLabelColor: HEX.dk2,
    valAxisLabelFormatCode: "0.00", valAxisLabelColor: HEX.dk2, catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 11, valAxisLabelFontSize: 11,
    valGridLine: { color: "E2E5EA", size: 0.5 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "t", legendFontSize: 12,
    showTitle: true, title: "Écart apparié moyen d'AP ou de rappel à 20 % des LOC", titleFontSize: 13, titleColor: HEX.dk1, ...chartText });
  card(s, 9.1, 1.6, 3.6, 5.0, "Lecture");
  txt(s, [
    { text: "Ce qui ne change pas", options: { bold: true, breakLine: true } },
    { text: "Aucun modèle ne bat la régression logistique (H1, H2).", options: { breakLine: true } },
    { text: " ", options: { breakLine: true } },
    { text: "Ce qui se renforce", options: { bold: true, breakLine: true } },
    { text: "H3a : +0,045, positive sur les 5 projets (p < 0,001).", options: { breakLine: true } },
    { text: " ", options: { breakLine: true } },
    { text: "Avec prudence", options: { bold: true, breakLine: true } },
    { text: "H4 : +0,020 (p = 0,034 au bootstrap, 0,44 au Wilcoxon sur 5 projets)." },
  ], { x: 9.35, y: 1.85, w: 3.1, h: 4.5, fontSize: 14, valign: "top" });
  s.addNotes("Sans POI, les conclusions ne changent pas : aucun modèle ne bat la régression logistique. En revanche, l'historique Git aide ExtraTrees encore plus nettement, sur les cinq projets.");

  // ---------------------------------------------------------------- 5. application
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Corrections" });
  s.addText("L'application utilise maintenant le test temporel", { placeholder: "title" });
  s.addImage({ path: "app_code.jpg", x: 0.6, y: 1.5, w: 7.4, h: 5.25, sizing: { type: "cover", w: 7.4, h: 5.25 }, objectName: "Capture : Analyser du code" });
  const appStats = [["0,817", "AUC sur Ant 1.7 avec les métriques CK converties (0,805 avec PROMISE)"], ["81,1 %", "accuracy de la LR entraînée sur Ant 1.3–1.6, AUC 0,800"], ["1.6", "version d'ajustement de la conversion CK → PROMISE (avant : 1.7, la version de test)"]];
  appStats.forEach(([b, l], i) => {
    const y = 1.55 + i * 1.75;
    card(s, 8.4, y, 4.3, 1.55, "Indicateur application " + (i + 1));
    txt(s, b, { x: 8.65, y: y + 0.15, w: 3.8, h: 0.65, fontSize: 30, bold: true, color: C.accent1, fontFace: THEME.headFontFace });
    txt(s, l, { x: 8.65, y: y + 0.8, w: 3.8, h: 0.65, fontSize: 13, color: C.text2, valign: "top" });
  });
  s.addNotes("L'application utilise maintenant le modèle du test temporel, entraîné sur Ant 1.3 à 1.6. La conversion CK est ajustée sur 1.6, et elle ne coûte rien : 0,817 contre 0,805.");

  // ---------------------------------------------------------------- 6. trois pistes
  pres.addSection({ title: "Pistes prioritaires" });
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Pistes prioritaires" });
  s.addText("Trois pistes d'information, aucune nouvelle architecture", { placeholder: "title" });
  const pistes = [
    [md.MdLeaderboard, "P1 · Normalisation par version", "Chaque variable devient son rang dans sa version. Git passe en taux : commits par jour de la fenêtre, lignes ajoutées et supprimées par ligne de la classe."],
    [md.MdFiberNew, "P2 · Classes nouvelles", "Âge de la classe, commits depuis sa création, expérience de l'auteur principal et part de ses corrections. Résultats séparés nouvelles / existantes."],
    [md.MdHub, "P3 · Co-modification dans la vue relationnelle", "Graphe des commits communs avant le tag : voisins, degré pondéré, part des voisins défectueux dans la version précédente. Imports, co-modification, ou les deux."],
  ];
  for (let i = 0; i < pistes.length; i++) {
    const [ic, t, d] = pistes[i]; const y = 1.6 + i * 1.7;
    await iconCircle(s, ic, 0.7, y + 0.1, 0.95, [C.accent1, C.accent2, C.text1][i], "Icône " + t);
    txt(s, t, { x: 1.95, y: y, w: 10.7, h: 0.5, fontSize: 20, bold: true });
    txt(s, d, { x: 1.95, y: y + 0.55, w: 10.7, h: 0.95, fontSize: 15, color: C.text2, valign: "top" });
  }
  txt(s, "Règle : chaque modification s'applique à la fusion et aux références avec les mêmes entrées ; tous les choix se font sur la validation.", { x: 0.7, y: 6.45, w: 12, h: 0.4, fontSize: 13, italic: true, color: C.accent2 });
  s.addNotes("Comme vous l'avez conseillé, je n'ai pas ajouté de modèle : seulement de l'information. Chaque piste est appliquée à la fusion et aux références avec les mêmes entrées.");

  // ---------------------------------------------------------------- 7. résultats Ant / Camel
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Pistes prioritaires" });
  s.addText("Les trois pistes aident sur Camel, pas sur Ant", { placeholder: "title" });
  const labs = ["Ant · Fusion", "Ant · LR", "Ant · ET", "Camel · Fusion", "Camel · LR", "Camel · ET"];
  s.addChart(pres.charts.BAR, [
    { name: "R0 (entrées des étapes 4–5)", labels: labs, values: [0.644, 0.636, 0.626, 0.392, 0.403, 0.521] },
    { name: "Trois pistes réunies", labels: labs, values: [0.621, 0.633, 0.605, 0.465, 0.476, 0.564] },
  ], { x: 0.6, y: 1.5, w: 8.3, h: 5.25, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent3, HEX.accent1],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000", dataLabelFontSize: 11, dataLabelColor: HEX.dk2,
    valAxisMinVal: 0, valAxisMaxVal: 0.8, valAxisLabelFormatCode: "0.0", valAxisLabelColor: HEX.dk2, catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 11, valAxisLabelFontSize: 11,
    valGridLine: { color: "E2E5EA", size: 0.5 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "t", legendFontSize: 12,
    showTitle: true, title: "AP de test (une seule évaluation)", titleFontSize: 13, titleColor: HEX.dk1, ...chartText });
  card(s, 9.3, 1.6, 3.4, 2.3, "Camel");
  txt(s, [{ text: "Camel 1.6", options: { bold: true, breakLine: true } }, { text: "Fusion et LR +0,073 (p < 0,001), ExtraTrees +0,043 (p = 0,001)." }], { x: 9.55, y: 1.8, w: 2.9, h: 1.9, fontSize: 15, valign: "top" });
  card(s, 9.3, 4.15, 3.4, 2.45, "Ant");
  txt(s, [{ text: "Ant 1.7", options: { bold: true, breakLine: true } }, { text: "Aucune piste n'aide la fusion. La co-modification seule aide la LR : 0,660 contre 0,636 (p = 0,038)." }], { x: 9.55, y: 4.35, w: 2.9, h: 2.1, fontSize: 15, valign: "top" });
  s.addNotes("Sur Camel, les trois pistes améliorent tous les modèles, de façon significative. Sur Ant, les modèles étaient déjà bons et l'information ajoutée est en partie redondante.");

  // ---------------------------------------------------------------- 8. classes nouvelles
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Pistes prioritaires" });
  s.addText("Beaucoup de classes « nouvelles » ne le sont pas", { placeholder: "title" });
  const nv = [["99 %", "des classes nouvelles d'Ant 1.7 ont un historique Git (91 % sur Camel) : la vue évolutive n'est pas masquée pour rien"],
    ["170 / 395", "classes « nouvelles » d'Ant 1.7 réellement créées depuis 1.6 ; les autres manquaient seulement au CSV PROMISE"],
    ["0,36 → 0,63", "AP de la LR sur les classes nouvelles de Camel avec les variables de P2"]];
  nv.forEach(([b, l], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 1.7, 3.85, 3.6, "Classes nouvelles " + (i + 1));
    txt(s, b, { x: x + 0.3, y: 2.0, w: 3.3, h: 1.0, fontSize: 38, bold: true, color: C.accent1, fontFace: THEME.headFontFace });
    txt(s, l, { x: x + 0.3, y: 3.1, w: 3.3, h: 2.0, fontSize: 15, color: C.text2, valign: "top" });
  });
  txt(s, "Sur Ant, les classes réellement nouvelles gagnent peu : AP de la fusion 0,385 → 0,407. Les résultats sont donnés pour trois groupes : nouvelles, existantes, réellement nouvelles.",
    { x: 0.6, y: 5.6, w: 12.1, h: 0.9, fontSize: 15, valign: "top" });
  s.addNotes("Beaucoup de classes « nouvelles » existaient déjà : elles manquaient seulement au fichier PROMISE précédent. Les nouvelles variables aident surtout les classes nouvelles de Camel.");

  // ---------------------------------------------------------------- 9. choix sur la validation
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Pistes prioritaires" });
  s.addText("La règle fixée à l'avance garde R0, de très peu", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [{ name: "AP de validation de la fusion (moyenne Ant / Camel)",
    labels: ["P1+P2+P3 co-modif.", "P1+P2", "P1+P2+P3 imports", "P1", "P1+P2+P3 les deux", "R0 (étapes 4–5)"], values: [0.493, 0.496, 0.503, 0.504, 0.509, 0.511] }],
  { x: 0.6, y: 1.5, w: 8.0, h: 5.2, barDir: "bar", chartColors: [HEX.accent3, HEX.accent3, HEX.accent3, HEX.accent3, HEX.accent3, HEX.accent1], invertedColors: [HEX.accent3],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000", dataLabelFontSize: 12, dataLabelColor: HEX.dk1,
    valAxisMinVal: 0.45, valAxisMaxVal: 0.52, valAxisLabelFormatCode: "0.00", valAxisLabelColor: HEX.dk2, catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
    valGridLine: { color: "E2E5EA", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title: "Critère de choix : AP de validation de la fusion, moyenne Ant / Camel", titleFontSize: 13, titleColor: HEX.dk1, ...chartText });
  card(s, 9.0, 1.6, 3.7, 5.0, "Lecture du choix");
  txt(s, [
    { text: "Validation et test se contredisent", options: { bold: true, breakLine: true } },
    { text: "Sur Camel, les pistes gagnent au test mais leur validation baisse sur Ant.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true } },
    { text: "Ordre de grandeur", options: { bold: true, breakLine: true } },
    { text: "L'initialisation seule fait varier l'AP de test de la fusion d'environ 0,02 sur Ant." },
  ], { x: 9.25, y: 1.85, w: 3.2, h: 4.5, fontSize: 15, valign: "top" });
  s.addNotes("Le choix se fait sur la validation, avec une règle fixée à l'avance. Elle garde R0, de très peu, car la validation et le test se contredisent sur Camel.");

  // ---------------------------------------------------------------- 10. budget
  pres.addSection({ title: "Points complémentaires" });
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Points complémentaires" });
  s.addText("Sous budget, trier par taille fait aussi bien que les modèles", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [{ name: "Rappel à 20 % des LOC",
    labels: ["CBS+", "EALR", "LR AutoSpearman", "LR (trois vues)", "Fusion adaptative", "ManualUp (plus petites d'abord)", "ExtraTrees (trois vues)"],
    values: [0.321, 0.410, 0.527, 0.529, 0.533, 0.555, 0.556] }],
  { x: 0.6, y: 1.5, w: 8.3, h: 5.2, barDir: "bar", chartColors: [HEX.accent3, HEX.accent3, HEX.accent2, HEX.accent2, HEX.accent2, HEX.accent1, HEX.dk1],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0%", dataLabelFontSize: 12, dataLabelColor: HEX.dk1,
    valAxisMinVal: 0, valAxisMaxVal: 0.7, valAxisLabelFormatCode: "0%", valAxisLabelColor: HEX.dk2, catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
    valGridLine: { color: "E2E5EA", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title: "Part des défauts trouvés en lisant 20 % des LOC, moyenne sur 8 projets", titleFontSize: 13, titleColor: HEX.dk1, ...chartText });
  card(s, 9.3, 1.6, 3.4, 5.0, "Lecture du budget");
  txt(s, [
    { text: "Mesure", options: { bold: true, breakLine: true } },
    { text: "Rappel à 10, 20 et 30 % des LOC, avec les LOC réellement consommées (18,2 à 20,0 % pour 20 %).", options: { breakLine: true } },
    { text: " ", options: { breakLine: true } },
    { text: "Résultat", options: { bold: true, breakLine: true } },
    { text: "ManualUp 55,5 % contre 55,6 % pour ExtraTrees : le résultat connu de la littérature sensible à l'effort." },
  ], { x: 9.55, y: 1.85, w: 2.9, h: 4.5, fontSize: 14, valign: "top" });
  s.addNotes("C'est le résultat le plus parlant : inspecter d'abord les plus petites classes trouve autant de défauts que le meilleur modèle. C'est un résultat connu dans la littérature, et nous le retrouvons.");

  // ---------------------------------------------------------------- 11. autres points + bonus
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Points complémentaires" });
  s.addText("Points complémentaires et bonus", { placeholder: "title" });
  const grid = [
    [md.MdLayers, "Toutes les versions + autres projets", "Déjà toutes les versions antérieures. Camel + versions d'Ant (sorties avant le test) : fusion +0,024 (p = 0,27), ExtraTrees −0,046 (p < 0,001)."],
    [md.MdFilterAlt, "LR AutoSpearman + log(1 + x)", "12 métriques gardées sur 20 (Ant), 11 (Camel). Moins bonne en AP (Ant 0,570 contre 0,636), équivalente sous budget."],
    [md.MdShowChart, "Tête « densité » de Poisson", "Rappel à 20 % plus faible sur Ant (0,217 contre 0,271) et sur Camel (0,473 contre 0,580) : non retenue."],
    [md.MdCloudQueue, "TabPFN sur Colab", "Notebook prêt avec les mêmes entrées et partitions (notebooks/TabPFN_Colab.ipynb) ; reste à l'exécuter."],
  ];
  for (let i = 0; i < grid.length; i++) {
    const [ic, t, d] = grid[i]; const x = 0.6 + (i % 2) * 6.15, y = 1.55 + Math.floor(i / 2) * 2.65;
    card(s, x, y, 5.95, 2.4, "Point " + t);
    await iconCircle(s, ic, x + 0.3, y + 0.3, 0.8, [C.accent2, C.accent2, C.accent1, C.text1][i], "Icône " + t);
    txt(s, t, { x: x + 1.3, y: y + 0.3, w: 4.4, h: 0.5, fontSize: 18, bold: true });
    txt(s, d, { x: x + 1.3, y: y + 0.85, w: 4.4, h: 1.4, fontSize: 14, color: C.text2, valign: "top" });
  }
  s.addNotes("Les autres points de la fiche sont faits. Ajouter d'autres projets, la sélection AutoSpearman et la tête Poisson n'apportent pas de gain. TabPFN est prêt pour Colab.");

  // ---------------------------------------------------------------- 12. données corrigées
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Points complémentaires" });
  s.addText("Trois problèmes de données trouvés et corrigés", { placeholder: "title" });
  const pb = [
    [md.MdEventBusy, "Fuite dans Ant 1.7", "Cinq commits faits par erreur sur le tag en octobre 2007, après la sortie (13/12/2006) ; ils touchaient 2 classes sur 745. Exclus."],
    [md.MdDateRange, "Dates de sortie fausses", "Camel, POI, Synapse : le tag pointe sur un déplacement du dépôt daté jusqu'à deux ans plus tard. Date retenue : le dernier commit ordinaire."],
    [md.MdWarningAmber, "Signal parasite du rang", "Une colonne constante valait 0,5 + 1/(2n) : la LR tombait sous le hasard sur Camel (0,145). Rang en (r − 1)/(n − 1), valeurs absentes à 0,5."],
  ];
  for (let i = 0; i < pb.length; i++) {
    const [ic, t, d] = pb[i]; const x = 0.6 + i * 4.1;
    card(s, x, 1.6, 3.85, 4.9, "Problème " + t);
    await iconCircle(s, ic, x + 0.3, 1.9, 0.9, C.accent5, "Icône " + t);
    txt(s, t, { x: x + 0.3, y: 3.0, w: 3.3, h: 0.5, fontSize: 18, bold: true });
    txt(s, d, { x: x + 0.3, y: 3.6, w: 3.3, h: 2.7, fontSize: 14, color: C.text2, valign: "top" });
  }
  s.addNotes("En chemin, j'ai trouvé une petite fuite dans les données Git d'Ant 1.7, des dates de sortie fausses et un biais dans le calcul des rangs. Tout est corrigé et documenté, sans changer les conclusions précédentes.");

  // ---------------------------------------------------------------- 13. projets réservés
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Points complémentaires" });
  s.addText("Projets réservés : pas de gain régulier", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [
    { name: "Δ AP", labels: ["Fusion", "LR", "ExtraTrees"], values: [-0.018, -0.030, -0.007] },
    { name: "Δ rappel à 20 % des LOC", labels: ["Fusion", "LR", "ExtraTrees"], values: [0.007, 0.029, 0.008] },
  ], { x: 0.6, y: 1.5, w: 7.6, h: 5.2, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent5, HEX.accent4],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "+0.000;-0.000", dataLabelFontSize: 12, dataLabelColor: HEX.dk1,
    valAxisMinVal: -0.04, valAxisMaxVal: 0.04, valAxisLabelFormatCode: "+0.00;-0.00", valAxisLabelColor: HEX.dk2, catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
    valGridLine: { color: "E2E5EA", size: 0.5 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "t", legendFontSize: 12,
    showTitle: true, title: "Trois pistes réunies contre R0, moyenne sur les 6 projets réservés", titleFontSize: 13, titleColor: HEX.dk1, ...chartText });
  card(s, 8.6, 1.6, 4.1, 5.0, "Lecture des projets réservés");
  txt(s, [
    { text: "Statut", options: { bold: true, breakLine: true } },
    { text: "Leurs résultats avaient déjà été vus à l'étape 5 : analyse complémentaire, pas une deuxième confirmation.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true } },
    { text: "POI", options: { bold: true, breakLine: true } },
    { text: "La normalisation ne règle pas POI : fusion 0,758 → 0,678, ExtraTrees reste à 0,77." },
  ], { x: 8.85, y: 1.85, w: 3.6, h: 4.5, fontSize: 15, valign: "top" });
  s.addNotes("Sur les projets réservés, présentés comme analyse complémentaire, il n'y a pas de gain régulier. La normalisation ne règle pas le cas de POI.");

  // ---------------------------------------------------------------- EXP 1. dataset principal
  pres.addSection({ title: "Expérimentation et validation" });
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Expérimentation et validation" });
  s.addText("Dataset principal : PROMISE, projets Apache Ant et Camel", { placeholder: "title" });
  s.addImage({ path: "capture_ant17.png", x: 0.6, y: 1.4, w: 12.1, h: 3.07, objectName: "Capture : extrait de ant-1.7.csv" });
  txt(s, "Extrait de ant-1.7.csv (8 classes sur 745). bug = nombre de défauts ; label = 1 si bug > 0 (cases orange).",
    { x: 0.6, y: 4.52, w: 12.1, h: 0.3, fontSize: 12, color: C.text2, italic: true });
  const dsCards = [
    ["Contenu", "1 ligne = 1 classe Java d'une version : son nom, 20 métriques CK (14 entières, 6 réelles : taille, complexité, couplage…) et son nombre de bugs."],
    ["Taille", "Ant : 5 versions (1.3 à 1.7), de 125 à 745 classes. Camel : 4 versions (1.0 à 1.6), de 339 à 965 classes. De 4 à 36 % de classes défectueuses selon la version."],
    ["Pourquoi ce choix", "Jeu de référence en prédiction de défauts, avec plusieurs versions : on apprend sur le passé et on prédit la version suivante. Même source que Rhazi et al."],
  ];
  dsCards.forEach(([t, b], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 4.95, 3.9, 1.85, "Dataset : " + t);
    txt(s, t, { x: x + 0.2, y: 5.05, w: 3.5, h: 0.4, fontSize: 16, bold: true, color: C.accent1 });
    txt(s, b, { x: x + 0.2, y: 5.45, w: 3.5, h: 1.3, fontSize: 13, valign: "top" });
  });
  s.addNotes("Notre dataset principal est PROMISE, sur les projets Apache Ant et Camel. Une ligne correspond à une classe Java d'une version, avec 20 métriques de code et son nombre de bugs. On l'a choisi parce qu'il a plusieurs versions : on apprend sur le passé et on prédit la version suivante, comme dans la réalité.");

  // ---------------------------------------------------------------- EXP 2. variables
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Expérimentation et validation" });
  s.addText("Les variables : trois vues de chaque classe", { placeholder: "title" });
  const vrows = [
    [hdr("Vue"), hdr("Variables"), hdr("Type"), hdr("Source / exemple")],
    ["S : structure", "20 métriques CK : wmc (complexité), cbo (couplage), rfc (appels), loc (taille)…", "numériques", "PROMISE. WaitFor (Ant 1.7) : wmc 9, cbo 5, loc 185"],
    ["E : évolution", "Variations depuis la version précédente, taux de commits par jour, part des corrections, lignes modifiées / taille", "numériques (taux)", "Historique Git, extrait jusqu'à la date de sortie"],
    ["G : liens", "Nombre de classes importées et importantes, voisins défectueux, co-modifications", "numériques", "Graphe des imports et co-modifications Git"],
    ["Ajout (relecture)", "Label de la classe dans la version précédente ; activité 30 / 90 jours avant la sortie", "binaire ; entiers", "PROMISE (version précédente) ; Git"],
    ["Cible", "Défectueuse ou non", "binaire (0 / 1)", "bug > 0 dans PROMISE"],
  ];
  s.addTable(vrows, { x: 0.6, y: 1.5, w: 12.1, colW: [2.2, 4.9, 1.9, 3.1], fontFace: THEME.bodyFontFace, fontSize: 14, color: HEX.dk1,
    border: { type: "solid", pt: 0.75, color: "D5D9E0" }, fill: { color: HEX.lt1 }, rowH: 0.82, valign: "middle", margin: 0.1 });
  s.addNotes("Chaque classe est décrite par trois vues : sa structure, son évolution dans Git, et ses liens avec les autres classes. Après la relecture, on a ajouté le label de la version précédente et l'activité récente.");

  // ---------------------------------------------------------------- EXP 3. expériences réalisées
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Expérimentation et validation" });
  s.addText("Les expériences réalisées", { placeholder: "title" });
  const exps = [
    ["1", "STAR", "Modèle d'origine : TCN sur 3 versions + GraphSAGE sur le graphe, fusion par le cosinus."],
    ["2", "Fusion à trois vues", "Encodeurs S, E, G et porte qui pondère chaque vue ; masque si une vue manque."],
    ["3", "Références simples", "Régression logistique (LR), ExtraTrees (ET3) ; ordre par risque / taille."],
    ["4", "Comparaisons", "Méthode de Rhazi et al., TabPFN (Colab, GPU) et LightGBM, mêmes données."],
    ["5", "Validation renforcée", "Réglage sur deux versions de validation ; label précédent et activité récente."],
  ];
  exps.forEach(([n, t, b], i) => {
    const x = 0.6 + i * 2.46;
    card(s, x, 1.55, 2.3, 3.9, "Expérience " + n);
    s.addShape(pres.shapes.OVAL, { x: x + 0.2, y: 1.8, w: 0.6, h: 0.6, fill: { color: C.accent1 }, line: { color: C.accent1 }, objectName: "Numéro " + n });
    txt(s, n, { x: x + 0.2, y: 1.8, w: 0.6, h: 0.6, fontSize: 20, bold: true, color: C.background1, align: "center", valign: "middle" });
    txt(s, t, { x: x + 0.2, y: 2.6, w: 1.95, h: 0.75, fontSize: 16, bold: true, valign: "top" });
    txt(s, b, { x: x + 0.2, y: 3.4, w: 1.95, h: 1.95, fontSize: 15, color: C.text2, valign: "top" });
  });
  card(s, 0.6, 5.7, 12.1, 1.0, "Protocole", C.text1);
  txt(s, "Toujours le même protocole : apprendre sur les versions passées, prédire la suivante ; réglages choisis sur la validation ; version de test regardée une seule fois.",
    { x: 0.85, y: 5.8, w: 11.6, h: 0.8, fontSize: 15, color: C.background1, valign: "middle" });
  s.addNotes("Nous avons fait cinq séries d'expériences, de STAR jusqu'à la validation renforcée. Le protocole est toujours le même : on apprend sur le passé, on règle sur la validation, et on ne regarde le test qu'une fois.");

  // ---------------------------------------------------------------- EXP 4. résultats
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Expérimentation et validation" });
  s.addText("Résultats : les modèles simples font aussi bien", { placeholder: "title" });
  const mods = ["LR (20 métr.)", "LR (3 vues)", "ExtraTrees", "Fusion", "LightGBM", "TabPFN", "Rhazi et al."];
  s.addChart(pres.charts.BAR, [
    { name: "Ant (plis 1.5 et 1.6)", labels: mods, values: [0.504, 0.457, 0.478, 0.486, 0.443, 0.416, 0.434] },
    { name: "Camel (plis 1.2 et 1.4)", labels: mods, values: [0.434, 0.494, 0.496, 0.484, 0.459, 0.452, 0.368] },
  ], { x: 0.6, y: 1.5, w: 8.1, h: 5.2, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent1, HEX.accent2],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000", dataLabelFontSize: 10, dataLabelColor: HEX.dk2,
    valAxisMinVal: 0, valAxisMaxVal: 0.6, valAxisLabelFormatCode: "0.0", valAxisLabelColor: HEX.dk2, catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 11, valAxisLabelFontSize: 11,
    valGridLine: { color: "E2E5EA", size: 0.5 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "t", legendFontSize: 12,
    showTitle: true, title: "AP moyenne sur les deux plis de validation", titleFontSize: 13, titleColor: HEX.dk1, ...chartText });
  const resCards = [["≈ 55 %", "des défauts trouvés en lisant 20 % du code (moyenne sur 8 projets)"], ["81,8 %", "d'accuracy sur Ant 1.7 avec le nouveau réglage du modèle de l'application (81,1 % aujourd'hui)"], ["+0,04", "d'AP sur Camel avec le label de la version précédente"]];
  resCards.forEach(([b, l], i) => {
    const y = 1.55 + i * 1.75;
    card(s, 9.1, y, 3.6, 1.55, "Résultat " + (i + 1));
    txt(s, b, { x: 9.35, y: y + 0.12, w: 3.1, h: 0.65, fontSize: 30, bold: true, color: C.accent1, fontFace: THEME.headFontFace });
    txt(s, l, { x: 9.35, y: y + 0.8, w: 3.1, h: 0.7, fontSize: 13, color: C.text2, valign: "top" });
  });
  s.addNotes("Sur la validation, la régression logistique et ExtraTrees font aussi bien que la fusion. Rhazi et al., TabPFN et LightGBM font moins bien. La recommandation : c'est l'information qui compte, pas l'architecture, et il faut trier les classes par risque par ligne de code.");

  // ---------------------------------------------------------------- EXP 5. validation externe
  s = pres.addSlide({ masterName: "CONTENU", sectionTitle: "Expérimentation et validation" });
  s.addText("Validation : au-delà d'Ant et de Camel", { placeholder: "title" });
  card(s, 0.6, 1.55, 5.9, 3.9, "Projets réservés");
  txt(s, [
    { text: "Fait : six projets Apache réservés", options: { bold: true, color: HEX.accent4, fontSize: 18, breakLine: true } },
    { text: "Xalan 2.7, Xerces 1.4.4, POI 3.0, Synapse 1.2, Velocity 1.6, Log4j 1.2.", options: { breakLine: true } },
    { text: "Mêmes 20 métriques, modèle appliqué sans changement.", options: { breakLine: true } },
    { text: "Déjà vus pendant le projet : analyse complémentaire, pas une preuve. Le run final aura lieu une seule fois, configuration figée." },
  ], { x: 0.85, y: 1.8, w: 5.4, h: 3.5, fontSize: 17, valign: "top", paraSpaceAfter: 10 });
  card(s, 6.8, 1.55, 5.9, 3.9, "Nouveau jeu de données");
  txt(s, [
    { text: "En cours : un jeu jamais vu", options: { bold: true, color: HEX.accent1, fontSize: 18, breakLine: true } },
    { text: "Yatish et al. (ICSE 2019) ou Herbold et al. (EMSE 2022) : défauts de projets Apache.", options: { breakLine: true } },
    { text: "Projets Java, au moins 3 versions, tags Git, sans les 8 projets déjà utilisés.", options: { breakLine: true } },
    { text: "Liste figée avant tout résultat ; aucun modèle lancé dessus pour l'instant." },
  ], { x: 7.05, y: 1.8, w: 5.4, h: 3.5, fontSize: 17, valign: "top", paraSpaceAfter: 10 });
  card(s, 0.6, 5.7, 12.1, 1.0, "Adaptation des données", C.text1);
  txt(s, "Adaptation des données : faire correspondre les noms de classes entre labels et métriques (classes internes, paquets déplacés) ; métriques CK converties à l'échelle PROMISE (R² de 0,90 à 0,97).",
    { x: 0.85, y: 5.8, w: 11.6, h: 0.8, fontSize: 14, color: C.background1, valign: "middle" });
  s.addNotes("Pour la généralisation, le modèle a déjà été appliqué sans changement à six autres projets Apache, mais on les connaît déjà. La vraie preuve viendra d'un jeu jamais vu, celui de Yatish ou d'Herbold : la liste des projets sera figée avant tout résultat.");

  // ---------------------------------------------------------------- 14. conclusion
  pres.addSection({ title: "Conclusion" });
  s = pres.addSlide({ masterName: "TITRE", sectionTitle: "Conclusion" });
  s.addText("Conclusion : des modèles simples, bien validés", { placeholder: "title" });
  s.addText([
    { text: "Sur la validation, LR et ExtraTrees font aussi bien que la fusion ; Rhazi et al., TabPFN et LightGBM font moins bien.", options: { bullet: true, breakLine: true } },
    { text: "Ce qui fait gagner : l'information (Git, label précédent) et le tri par risque par ligne, pas l'architecture.", options: { bullet: true, breakLine: true } },
    { text: "Suite : configuration figée (LR + ExtraTrees), run unique sur les 6 projets réservés, puis un jeu de données jamais vu.", options: { bullet: true } },
  ], { placeholder: "body", fontSize: 17, paraSpaceAfter: 6 });
  s.addNotes("En conclusion, des modèles simples, bien validés, font aussi bien que les modèles complexes. Ce qui fait gagner, c'est l'information et l'ordre d'inspection. La suite : figer la configuration, faire le run final, puis confirmer sur un jeu de données jamais vu.");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("written", OUT);
})().catch((e) => { console.error(e); process.exit(1); });
