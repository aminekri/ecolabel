/* EcoLabel: task classifier + answer-length predictor (CLAUDE.md 4.4, 4.5).
 *
 * Runs extension/model.json, exported from scikit-learn by notebook 03:
 *   TfidfVectorizer(analyzer="char_wb", ngram_range=(3,5), lowercase=True, sublinear_tf=True, max_features=20000)
 *   + LogisticRegression(class_weight="balanced")      -> task label + probabilities
 *   + Ridge on the same TF-IDF vector (log of words)    -> predictWords()
 *
 * charWbNgrams() and the classification arithmetic are the runner verified against scikit-learn (8/8 labels, max
 * probability difference 2.6e-7); here the TF-IDF step is only split out (features) so classify() and predictWords()
 * can share it.  The Python twin is engine/classifier.py; tests/parity/parity.js checks both give the same numbers.
 *
 * Plain JavaScript, no dependencies.  The prompt text is processed in memory and never stored or sent anywhere.
 * Loaded by content.js and popup.js as a classic script (global EcoClassifier) and by the Node parity test (require).
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.EcoClassifier = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const MAX_LOG_WORDS = 20.0; // numerical guard for exp(); far beyond any real answer (same constant as engine/classifier.py)

  // scikit-learn's analyzer="char_wb" (lowercase=True): n-grams inside each word, padded with a space on each side.
  function charWbNgrams(text, minN, maxN) {
    const words = text.toLowerCase().replace(/\s\s+/g, " ").split(/\s+/).filter(Boolean);
    const out = [];
    for (const raw of words) {
      const w = Array.from(" " + raw + " ");
      for (let n = minN; n <= maxN; n++) {
        let offset = 0;
        out.push(w.slice(offset, offset + n).join(""));
        while (offset + n < w.length) { offset++; out.push(w.slice(offset, offset + n).join("")); }
        if (offset === 0) break;
      }
    }
    return out;
  }

  // L2-normalised sublinear TF-IDF of the text: [[feature index, value], ...] (only n-grams of the vocabulary).
  function features(model, text) {
    const [minN, maxN] = model.ngram_range;
    const counts = new Map();
    for (const g of charWbNgrams(text, minN, maxN)) {
      const idx = model.vocabulary[g];
      if (idx !== undefined) counts.set(idx, (counts.get(idx) || 0) + 1);
    }
    const feats = []; let norm = 0;
    for (const [idx, c] of counts) { const v = (1 + Math.log(c)) * model.idf[idx]; feats.push([idx, v]); norm += v * v; }
    norm = Math.sqrt(norm) || 1;
    return feats.map(([idx, v]) => [idx, v / norm]);
  }

  // Task label, confidence and the probability of every class.  `feats` (optional) = features(model, text), to avoid recomputing it.
  function classify(model, text, feats) {
    feats = feats || features(model, text);
    const scores = model.coef.map((row, k) => feats.reduce((s, [idx, v]) => s + row[idx] * v, model.intercept[k]));
    const m = Math.max(...scores); const exps = scores.map(s => Math.exp(s - m)); const z = exps.reduce((a, b) => a + b, 0);
    const probs = exps.map(e => e / z); const best = probs.indexOf(Math.max(...probs));
    const byClass = {}; model.classes.forEach((c, i) => { byClass[c] = probs[i]; });
    return { label: model.classes[best], confidence: probs[best], probs: byClass };
  }

  // Predicted number of words in the answer (exp of the ridge output), or null if model.json has no length model.
  function predictWords(model, text, feats) {
    const len = model.length;
    if (!len) return null;
    feats = feats || features(model, text);
    const logWords = feats.reduce((s, [idx, v]) => s + len.coef[idx] * v, len.intercept);
    return Math.exp(Math.min(Math.max(logWords, 0.0), MAX_LOG_WORDS));
  }

  return { charWbNgrams, features, classify, predictWords, MAX_LOG_WORDS };
});
