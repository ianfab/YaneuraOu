// Pruning audit (fired-decision verification), port of the Beyondfish PRUNING_AUDIT method.
// Build with -DMO_ORACLE -DPRUNE_AUDIT (uses the MO journal for exact rollback of verification searches).
#ifndef PRUNE_AUDIT_H_INCLUDED
#define PRUNE_AUDIT_H_INCLUDED
#ifdef PRUNE_AUDIT
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include "mo_oracle.h"
namespace YaneuraOu::AUD {
enum Tech { T_TT, T_RAZOR, T_RFP, T_NMP, T_PCUT, T_PCSMALL, T_MCUT, T_LMP, T_CFUT, T_CSEE, T_HIST, T_QFUT, T_QSEE, T_N };
inline const char* tname[T_N] = {"tt", "razor", "rfp", "nmp", "pcut", "pcsmall", "mcut", "lmp", "cfut", "csee", "hist", "qfut", "qsee"};
struct State {
    FILE* f = nullptr;
    uint64_t rng = 0x9E3779B97F4A7C15ULL;
    double rate[T_N] = {0.01, 0.05, 0.01, 0.05, 0.05, 0.05, 0.1, 0.05, 0.02, 0.02, 0.05, 0.005, 0.01};
    int skipTech = -1, skipPly = -1;
    bool busy = false;
    State() {
        const char* nm = std::getenv("AUD_OUT");
        f = std::fopen(nm ? nm : "audit.csv", "a");
        double sc = std::getenv("AUD_SCALE") ? std::atof(std::getenv("AUD_SCALE")) : 1.0;
        for (auto& r : rate) r *= sc;
        if (const char* s = std::getenv("AUD_SEED")) rng ^= uint64_t(std::atoll(s)) * 0xBF58476D1CE4E5B9ULL;
    }
    ~State() { if (f) std::fclose(f); }
    double u() {
        rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
        return double((rng * 0x2545F4914F6CDD1DULL) >> 11) / double(1ULL << 53);
    }
    bool want(int t) { return f && !busy && !MO::st().guard && u() < rate[t]; }
    // dir: +1 predicted v>=beta, -1 predicted v<=alpha ; for move rules dir=-1 and v is the move score
    void row(int t, int dir, int depth, int cut, int ply, int v, int alpha, int beta, uint64_t cost, int aux, int tthit, int mc, int ab) {
        std::fprintf(f, "%s,%d,%d,%d,%d,%d,%d,%d,%llu,%d,%d,%d,%d\n", tname[t], dir, depth, cut, ply, v, alpha, beta,
                     (unsigned long long) cost, aux, tthit, mc, ab);
    }
};
inline State& st() { static State s; return s; }
}
#endif
#endif
