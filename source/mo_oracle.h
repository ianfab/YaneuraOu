// Move-ordering oracle (task MO-OR). Compiled only with -DMO_ORACLE; the default build is unchanged.
// At non-PV nodes with depth >= K a shadow search of the same node is run with the normal
// ordering; histories, TT writes, stack and node counters are rolled back afterwards (journal as in
// the A1 margin audit). The shadow's beta-reaching move is then tried first in the real search.
#ifndef MO_ORACLE_H_INCLUDED
#define MO_ORACLE_H_INCLUDED

#ifdef MO_ORACLE

    #include <cstdint>
    #include <cstdio>
    #include <cstdlib>
    #include <cstring>
    #include <string>
    #include <vector>

namespace YaneuraOu::MO {

struct HEnt {
    void* p;
    void (*fn)(void*, int);
    int old;
};
struct TEnt {
    void*   cl;
    uint8_t d[32];
};
struct Rec {
    uint32_t move;
    uint64_t nodes;
    int      value;
    int      idx;
    int      stage;  // 0 tt, 1 good capture, 2 good quiet, 3 bad move (stock picker stage)
    int      cap;
    int      inhand;  // -1 no capture, 0 captured type not in hand, 1 already in hand
    int      ptype;
    int      mtype = 0;
    int      see0 = 0;
};

// stats[cut][depthbin][class]
enum Cls { C_NOBETA, C_SAME, C_TT, C_GCAP, C_BCAP, C_GQUIET, C_BQUIET, C_N };
inline const char* cls_name[C_N] = {"nobeta", "same-first", "tt", "goodcap", "badcap", "goodquiet", "badquiet"};

struct State {
    int  K       = 0;      // min depth, 0 = oracle off
    int  mode    = 0;      // 0 shadow best move, 1 min-subtree beta-reaching (full width)
    char var     = 'A';    // A all, B quiet only, C capture only, D cut nodes only, E quiet reorder only
    bool ignore  = false;  // run shadow but do not use its result (rollback test)
    bool allOrder = false;
    int  guard   = 0;
    bool jon     = false;
    int  shadowPly = -1;
    bool fullWidth = false;
    bool aborted = false;
    uint64_t startNodes = 0, cap = 1000000, nAborted = 0;
    std::vector<HEnt> hj;
    std::vector<TEnt> tj;
    std::vector<Rec>  rec;
    uint64_t cnt[2][3][C_N] = {};
    uint64_t gainNodes[2][3] = {};   // sum of subtree nodes of moves preceding the oracle move (shadow)
    uint64_t oracleNodes[2][3] = {}; // sum nodes of oracle move subtree (shadow)
    uint64_t shadowNodesTotal = 0, nodesTested = 0;
    // capture stats at cut nodes: [stage good=0/bad=1][inhand 0/1] : searched, value>=beta, is oracle move
    uint64_t capN[2][2] = {}, capB[2][2] = {}, capO[2][2] = {};
    uint64_t capTypeN[16][2] = {}, capTypeO[16][2] = {};
    uint64_t cmN[2][16][16][2] = {}, cmO[2][16][16][2] = {};
    uint64_t cntChk[2][3][C_N] = {};  // bad captures: [captured full type][mover full type][see>=0]
    std::string statsFile;

    State() {
        if (const char* v = std::getenv("MO_K")) K = std::atoi(v);
        if (const char* v = std::getenv("MO_MODE")) mode = std::atoi(v);
        if (const char* v = std::getenv("MO_VAR")) var = v[0];
        if (const char* v = std::getenv("MO_IGNORE")) ignore = std::atoi(v) != 0;
        if (const char* v = std::getenv("MO_STATS")) statsFile = v;
        if (const char* v = std::getenv("MO_CAP")) cap = std::atoll(v);
    }
    ~State() {
        if (statsFile.empty() || !K)
            return;
        FILE* f = std::fopen(statsFile.c_str(), "a");
        if (!f)
            return;
        const char* dn[3] = {"d6-7", "d8-10", "d11+"};
        for (int c = 0; c < 2; ++c)
            for (int d = 0; d < 3; ++d)
            {
                std::fprintf(f, "STAT cut=%d depth=%s", c, dn[d]);
                for (int k = 0; k < C_N; ++k)
                    std::fprintf(f, " %s=%llu", cls_name[k], (unsigned long long) cnt[c][d][k]);
                std::fprintf(f, " gainNodes=%llu oracleNodes=%llu\n", (unsigned long long) gainNodes[c][d],
                             (unsigned long long) oracleNodes[c][d]);
            }
        for (int g = 0; g < 2; ++g)
            for (int h = 0; h < 2; ++h)
                std::fprintf(f, "CAP stage=%s inhand=%d searched=%llu reachbeta=%llu oracle=%llu\n", g ? "bad" : "good", h,
                             (unsigned long long) capN[g][h], (unsigned long long) capB[g][h], (unsigned long long) capO[g][h]);
        for (int t = 0; t < 16; ++t)
            for (int h = 0; h < 2; ++h)
                if (capTypeN[t][h])
                    std::fprintf(f, "CAPT badtype=%d inhand=%d searched=%llu oracle=%llu\n", t, h,
                                 (unsigned long long) capTypeN[t][h], (unsigned long long) capTypeO[t][h]);
        for (int k = 0; k < 2; ++k)
        for (int a = 0; a < 16; ++a)
            for (int b = 0; b < 16; ++b)
                for (int c = 0; c < 2; ++c)
                    if (cmN[k][a][b][c])
                        std::fprintf(f, "CM chk=%d cap=%d mover=%d see0=%d searched=%llu oracle=%llu\n", k, a, b, c,
                                     (unsigned long long) cmN[k][a][b][c], (unsigned long long) cmO[k][a][b][c]);
        for (int c = 0; c < 2; ++c)
            for (int d = 0; d < 3; ++d)
            {
                std::fprintf(f, "CHKSTAT cut=%d depth=%s", c, dn[d]);
                for (int k = 0; k < C_N; ++k)
                    std::fprintf(f, " %s=%llu", cls_name[k], (unsigned long long) cntChk[c][d][k]);
                std::fprintf(f, "\n");
            }
        std::fprintf(f, "TOTAL nodesTested=%llu aborted=%llu\n", (unsigned long long) nodesTested, (unsigned long long) nAborted);
        std::fclose(f);
    }
};

inline State& st() {
    static State s;
    return s;
}

inline void note_hist(void* p, void (*fn)(void*, int), int old) {
    State& s = st();
    if (s.jon)
        s.hj.push_back({p, fn, old});
}
inline void note_tt(void* cl) {
    State& s = st();
    if (s.jon)
    {
        TEnt e;
        e.cl = cl;
        std::memcpy(e.d, cl, 32);
        s.tj.push_back(e);
    }
}
inline void begin() {
    State& s = st();
    s.hj.clear();
    s.tj.clear();
    s.jon = true;
}
inline void rollback() {
    State& s = st();
    s.jon = false;
    for (size_t i = s.hj.size(); i-- > 0;)
        s.hj[i].fn(s.hj[i].p, s.hj[i].old);
    for (size_t i = s.tj.size(); i-- > 0;)
        std::memcpy(s.tj[i].cl, s.tj[i].d, 32);
    s.hj.clear();
    s.tj.clear();
}

}  // namespace YaneuraOu::MO

#endif
#endif
