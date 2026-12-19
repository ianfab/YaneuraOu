# YaneuraOu (V10.00beta) vs Stockfish master: search + move ordering, structural comparison

Sources
- SF = /home/user/beyondfish/src/search.cpp, movepick.cpp, history.h (working tree; = SF master of about 2026-12-08..12 plus the Beyondfish "OppOnlyMove" patch at SF 70-74 / 1696-1701, default 0, so a no-op). Upstream c256bd08 (2026-12-13) is in the repo and differs only cosmetically plus db13f96 (staticEvalDiff guard), 2c24570, bd7666c/99b07a0 (TB seekMate) and 88fe5ab (non-AVX512 MoveSorter).
- YO = `git show HEAD:source/engine/yaneuraou-engine/yaneuraou-search.cpp` (5832 lines), plus HEAD movepick.cpp, history.h and tt.cpp. Copies are in scratchpad/yo/.
  WARNING: the YO working tree is being modified while I work (MO_ORACLE instrumentation, +150 lines in search.cpp, also history.h, movepick.cpp/h, tt.cpp and a new mo_oracle.h). All YO line numbers below refer to HEAD, not to the working tree.
- Method: comment-stripped line-by-line diff (scratchpad/cdiff.py; output in scratchpad/search_diff.txt and id_diff.txt).
  search(): 565 normalized code lines are textually identical to SF. Nearly every differing line is an `#if STOCKFISH / #else` shogi branch, an ASSERT, or a fixed-point (Q8/Q10) rewrite that is numerically identical.

## 1. Which SF version
YO's search is a 1:1 port of **SF master from about 2026-12-06**. It is not SF 17/17.1. The evidence:
- It contains SF commits up to 2026-12-06:
  - 96b1f64 (near-miss NMP depth--), YO 3105
  - 39a2bc7 (no LMR adjustments at depth 1), YO 3626ff `if (PvNode || depth > 1)`
  - cc5e425 (`depth + (!inCheck && staticEval <= bestValue)` in update_all_stats), YO 4104
  - 12e8077 (failHighRecovery removed), YO 1365
  - 4b89b17 (`if (rootNode` without rootDepth>=2), YO 3819
  - 15ee71a (`nullValue >= beta-57` without `nullValue<beta`), YO 3105
- It lacks the 2026-12-08 commits:
  - a37ad9c "Unify the capture history key": YO still uses `ss->captureToAttacked` plus explicit indexing, YO 1910 / 3359 / 3684 / 4151 / 5177 / 5205, vs SF `capture_entry()` / `ss->captureEntry`, SF 728 / 1258 / 1427 / 1692 / 2079 / 2089.
  - feb944e: the revert of 15ee71a. YO keeps the reverted form deliberately; its comment at YO 3102 says an unproven winning null score also takes that branch.
  - 4c3a14e: TB MultiPV sort. Not applicable to shogi.
  - db13f96 (12-13): the staticEvalDiff `is_valid` guard. YO 2727-2728 has the pre-fix form.
- In-code "Stockfish 16/17" comments (YO 426, 1103, 1329-1332, 2391, 5154, 5220) are historical notes only.
- YO's git history is a 50-commit shallow graft (2026-12-11). No sync commit is visible.

## 2. Technique table
Status legend: ID = identical (code and constants). ID-fx = identical value, rewritten in fixed point. RT = same structure, retuned. MOD = shogi-adapted condition. OLD = older SF variant. MISS = missing in YO. YO = YO only.

| Technique | SF (lines, formula) | YO (lines) | Status |
|---|---|---|---|
| TT probe / ttPv | 879-886 | 2440-2505. Probe takes `pos` (legality/key check); `Move::win()` TT move triggers a declaration-win recheck (2474-2484) | ID + YO |
| TT cutoff | 937-942: `!PvNode && ttDepth > depth-(v<=beta)`, bound ok, `cutNode==(v>=beta) \|\| depth>4` | 2755ff | ID |
| TT-cut history | 945-953: quiet ttMove `update_quiet_histories(142*depth)`; prior quiet early move contHist -2240 | 2779-2788 | ID |
| TT-cut lookahead (depth>=7, probe child, same fail side) | 958-977, gated by `rule50<96` | 2802-2832. No rule50 gate; adds `pseudo_legal(…, generate_all_legal_moves)` | MOD |
| TT entry penalize on failed cut | 980-987, depth>5 | 2846 | ID |
| Static eval / TT value as eval | 889-918 | 2633-2700 | ID |
| Correction history | 109-154: pawn[queen?] w14120, minor w9650, nonpawn W/B w12401, cont-corr ss-2/-4/-6 (8335/8337/6237, default 76511), /131072. Update weights 1, 144/128, 179/128, 124/70/32 | 343-399. Same weights. `pawn` has no queen index (349, 385). Shogi keys: pawn = board pawns, minor = L/N/S/G + promoted minors, nonpawn = everything else per colour, board-only (hands excluded), position.cpp 264-274 | ID (keys adapted) |
| Correction update at node end | 1723-1730: `(bestValue-staticEval)*depth*(bestMove?12:19)/128`, *1057/1024 | 4199-4207 | ID |
| improving / opponentWorsening | 926-927 | 2727-2728 | ID (pre-db13f96 form) |
| Hindsight depth adjust (priorReduction) | 930-933: `>=3 && !oppWorsening` → depth++; `>=2 && evalSum>166` → depth-- | 2744ff | ID |
| Eval-diff quiet-ordering update | 1048-1054: `clamp(-(e1+e0),-191,177)+60`; mainHist *10, pawnHist *14 | 2936-2944 (Q8) | ID-fx |
| Razoring | 1060: `allNode && eval < alpha - 339*depth && !seekMate` → qsearch | 2957 | ID |
| Reverse futility | 1065-1076: `!ttPv && depth < (seekMate?6:19)`, mult = min(45+4d,87) - 20*!ttHit; margin = mult*d - (2790*improving + 316*oppWorse)*mult/1024 + abs(corr)/187260; returns (702β+322e)/1024 | 2982-2998 | ID-fx (betaWeight 702) |
| Null move | 1080-1126: cutNode, `staticEval + 50*priorNMPFailHigh >= β - 14d - 46*impr + 368`, non_pawn_material, ply>=nmpMinPly, β>=-2028; R = 7 + d/3 + clamp((se-β)/261, 0, ply/2) - (thread&1); seekMate halves R; verification if depth>=16 (nmpMinPly = ply + 3(d-R)/4); near-miss depth-- | 3005-3105. No non_pawn_material condition (3011-3015). β>=-2000 (3022). `ply*512/1024` = ply/2. Near-miss branch without `nullValue<beta` | RT (minimal) + MOD |
| IIR | 1134: `!followPV && !allNode && depth>=6 && !ttMove` → depth-- | 3124 | ID |
| ProbCut | 1140-1177: β+242-66*improving, depth>=3, qsearch then depth-(impr?5:3), TT store, returns v-(pcβ-β) | 3140-3200 | ID |
| Small ProbCut (also in check) | 1184-1187: β+404, TT lower bound with ttDepth>=d-4 | 3210-3214 | ID |
| Move-count pruning | 1248: `mc >= (3+d²)/(2-improving)` → skip_quiet_moves | 3344-3345. Gate is `!rootNode && !is_loss(bestValue)`; SF also requires non_pawn_material (1245 vs 3338) | MOD |
| Capture futility | 1261-1267: lmrDepth<8, se+234+238*lmrD+PV[cap]+117*captHist/1024 | 3374 | ID (shogi PieceValue) |
| Capture/check SEE prune | 1272-1275: margin 173d + captHist*33/1024; `alpha>=DRAW \|\| npm != PV[moved]` | 3386-3395. Only `alpha >= VALUE_DRAW` (stalemate clause removed) | MOD |
| ContHist pruning | 1279-1285: (961*ch0 + 923*ch1 + 1012*pawnHist)/1024 < -4346*d | 3409 | ID |
| lmrDepth history adjustment | 1288-1291: +69*mainHist/32; `lmrDepth += hist / lmr_divisor(d)`, divisor 2989+6(d-9)(d-8) | 3417, divisor at 278 | ID |
| Quiet futility | 1293-1303: se + 112*lmrD + 86*(se>alpha) + 152, lmrD<12, not in check | 3420ff | ID |
| Quiet SEE | 1308: -25*lmrD² | 3452 | ID |
| Singular extension | 1325-1350: depth >= 6+ttPv, ttDepth>=d-3, !is_shuffling, !seekMate; sβ = ttV - (947d + 970*(ttPv&&!PV)*d)/1024; sDepth = newDepth/2; double margin -2+191PV-161!ttCap-corrAdj-383*ttMoveHist/32768-37*(ply>rootDepth); triple margin 70+267PV-198!ttCap+79ttPv-corrAdj-42*(…); depth++ on singular | 3500-3545 | ID |
| Multi-cut | 1358-1370: v>=β → ttMoveHistory -396-102d, correction update, return v | 3570-3585 | ID |
| Negative extension | 1382: `ttV>=β \|\| cutNode` → -3 | 3604 | ID |
| Check extension | none | none | ID (both absent) |
| is_shuffling | 175-182: rule50>=10, rep_window>=6, ply>=20, from/to chain | 446-470. No rule50; drops excluded | MOD |
| LMR base | 1972-1974: table 2872/128*ln(i); r = rd*rm + !impr*rd*rm*193/512 + 961 | 262-265, 4971-4974 | ID |
| LMR adjustments | PV -532; ttPv +958 (pre-pruning); ttPv -3188-986PV-889(ttV>α)-(ttD>=d)(834+933cut); +696; -70*mc; -abs(corr)/25622; cutNode +4267+1031!tt; ttCapture +1057; cutoffCnt>1 +257+1061(>2)+1154all; ttMove -1909; statScore (2236 mainH + 1160 ch0 + 1082 ch1)/1024 or capture (973 PV + 124 capH)/128, r -= ss*429/4096; quiet +3*clamp(α-eval,-64,96); allNode r += r*268/(256d+286); seekMate. SF 1235-1446 | 3310-3710 | ID |
| LMR search / post-LMR | 1456-1478: d = max(1, newDepth + min(-r/1024, ply<2*rootDepth ? 2 : 0)) + PV; doDeeper v > best+58, doShallower v < best+8; contHist +1305 | 3739-3772 | ID |
| Full-depth non-LMR | 1486-1491: !ttMove r+=1244; -(r>5114) - (r>5309 && nd>2) | 3787-3793 | ID |
| PV re-search min depth | 1505-1509 | 3819 | ID |
| Equal-score bestmove jitter `inc` | 1600 | 3986 | ID |
| Fail-high value blend | 1644: (bv*d+β)/(d+1) | 4070 | ID |
| No moves | 1650: mate or stalemate draw | 4091-4092: always mated | MOD (no stalemate in shogi) |
| Qsearch | 1745-1969: TT cut; stand-pat blend (478bv+546β)/1024; futBase se+316; skip non-check non-recapture after mc>2; futility; SEE(α-futBase); captures only, no quiet checks; SEE -74; fail-high blend (482,542) | 4242-4970. Stand-pat blend 441/583 (4653-4654). Everything else ID | RT (1 param) + YO |
| Qsearch YO-only | — | declaration win (4494-4517); ttMate/try-rule (4519-4526); **mate_1ply at every non-check node without a TT hit** (4589-4627, TT-stored); ReadTT template (qsearch_pv) | YO |
| Search YO-only | — | declaration win (2523-2558); mate_1ply at non-root, no-TT-hit, non-excluded, not-in-check nodes (2571-2623); shogi repetition types (superior/inferior/perpetual, 2300-2323); MaxMovesToDraw; lazy-evaluate hook for classic evals (2207-2253) | YO |
| Aspiration | 400-460: δ = 5 + thread%8 + meanSq/11172 around averageScore; fail-high depth reduction; δ += 49δ/128 | 1339-1455 | ID |
| seekMate | 363, 405: 750 + 220000/d² | 1244-1245 (const = 750) | ID-fx |
| update_all_stats | 2056-2089: bonus min(133d-85,1379) + 378(tt) + 38*prevStat/1024, *(1 + n/256); malus min(968d-235,2244); quiet best *903/1024; quiets *1168/1024 decaying *922/1024; capture +1423 / -1380; early prior quiet refutation -malus*704/1024 | 5126-5206 | ID (OLD capture key) |
| ContHist update | 2095-2118: plies {1:511, 2:345, 3:151, 4:257, 6:203}, positive-count multipliers {95..119}, +73 for i<2, only ≤2 in check | 5223-5250 | ID |
| update_quiet_histories | 2123-2135: main, lowPly (ply<5) *734, cont *795, pawnHist *1056/423 | 5258-5272 | ID |
| Fail-low prior-quiet bonus | 1663-1684: bonusScale -235 - stat/109 + min(59d,431) + 200(mc>8) + 152 + 153; scaled min(148d-83,1217); cont *286/16384, main *212/32768, pawnHist *329/8192 | 4120-4140 | ID |
| Prior-capture fail-low | 1692: captureEntry += 847 | 4149-4151 | ID (OLD key form) |
| ttMoveHistory | 1659: ±948/-786 | 4106 | ID |
| History init | 757-776: main -5, capt -731, cont -553, ttMove -40, corr 5; lowPly 105 per iteration | 1966-1997, 1200 | ID |
| MovePicker stages | TT → INIT → GOOD_CAPTURE (SEE ≥ -v/18) → GOOD_QUIET (> -14000, partial sort -3560d) → BAD_MOVES; EVASION; QSEARCH (captures); PROBCUT. movepick 30-56, 279-356 | movepick 497-610. Adds *_ALL generation (GenerateAllLegalMoves); TT move needs pseudo_legal + legal (193, 229) | ID + MOD |
| Capture score | 222: captHist[pc][to][threat][cap] + 7*PV[cap] | 360-369 (Q8) | ID-fx |
| Quiet score | 230-252: 2main + 2pawnHist + ch0 + ch1 + ch2 + ch3 + ch5 (plies 1-4 and 6); threatByLesser ±20*PV[pt]; lowPly 8*lph/(1+ply); check + SEE(-75) → +16384 | 398-441 (Q8). threatByLesser built over the shogi piece-value order (283-313); drops have no from-threat | ID-fx / MOD |
| Evasions | captures PV + 2^28, else main + ch0 | 452 | ID |
| Killers / countermove | none | none | ID (both absent) |
| History sizes | PawnHistory 8192, corr 2*65536, LOW_PLY 5, capture limit 10692 | history.h 27, 33, 200 | ID |
| Time management | 613-666: fallingEval, timeReduction interpolate(4.96…), bestMoveInstability 1.077+2.229x, nodesEffort interpolate, single-move 500 ms * npmsec, stop on mate_in(3)/mated_in(2) | 1666-1831. Same constants (Q10 rewrites); no mate-score early stop; time rounded to whole seconds via tm.search_end; plus a YO mate-distance iteration break (1617-1632) | ID-fx + MOD |

## 3. Newest SF items absent from YO, and differing parameters
Absent from YO (all from the last ~2 weeks of SF master):
- a37ad9c capture-history key unification (2026-12-08). Probably a no-op refactor/speedup, since the same [pc][to][threat][captured] index is used.
- feb944e revert: SF restored `nullValue < beta` in the near-miss NMP branch. YO keeps the 15ee71a form.
- db13f96 (12-13) staticEvalDiff `is_valid` guard.
- 88fe5ab SSE2/NEON MoveSorter. YO only has the AVX512 sorter.
- 4c3a14e and bd7666c/99b07a0 TB handling (not applicable to shogi).

Every larger SF technique of 2024-2026 is present in YO, including:
- correction histories (pawn, minor, nonpawn, cont-corr 2/4/6)
- ttMoveHistory
- lowPlyHistory
- pawnHistory, shared across threads per NUMA node
- threat-by-lesser quiet scoring
- hindsight priorReduction depth adjustment
- priorNMPFailHigh
- seekMate
- followPV/IIR
- is_shuffling
- lmr_divisor
- cutoffCnt-based LMR
- the fail-low bonusScale

Parameters where YO differs from SF:
- Qsearch stand-pat blend: 441/583 vs SF 478/546 (YO 4653 vs SF 1839).
- NMP: β >= -2000 vs -2028 (YO 3022). Effectively the same.

Everything else uses SF's chess-SPSA constants unchanged. The Q8/Q10 rewrites (betaWeight 702, nmpPlyCapQ10 512, evalDiffQ8, quietScoreQ8, seekMateThresholdBase 750, the TM constants) look like hooks for a tuning harness. All of them are currently set to SF's values, and register_tuning_options/apply_tuning_values are empty (YO 249-260).

Structural removals in YO, for shogi (no pawn endings, no stalemate):
- the non_pawn_material gate in NMP and in the step-15 pruning gate
- the stalemate clause in capture SEE pruning
- the stalemate result when no moves remain
- the rule50 gates (TT lookahead, is_shuffling)

Scale caveat: all search margins are absolute eval units. SF PieceValue pawn = 208 (types.h:198); YO PawnValue = 90 (evaluate.h:151), and shogi NNUE eval scales differ again. Identical constants therefore do not mean identical pruning aggressiveness. In pawn units, YO prunes and reduces with margins that are effectively more than 2x wider. This is the most obvious untuned area, but its actual effect has not been measured.
