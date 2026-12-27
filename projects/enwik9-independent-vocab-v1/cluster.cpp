// M4. The bigram list is keyed by token, including multiplicities.
// Rebuild class counts independently after each pass to check all incremental moves.
#include <algorithm>
#include <array>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <vector>
using namespace std;
using Row = array<int,64>;
struct Table {
    array<Row,64> n{};
    Row left{}, right{};
};
int main(int argc,char **argv) {
    if (argc!=3) return 1;
    int size=stoi(argv[1]), bits=stoi(argv[2]);
    if (size<256 || size>8192 || size%8 || bits<4 || bits>6) return 1;
    int a=1<<bits;
    vector<int> ids, freq(size), cl(size,a-1), order, self(size);
    vector<vector<int>> before(size), after(size);
    for (int lo; (lo=cin.get())!=EOF;) {
        int hi=cin.get(), w=lo+256*hi;
        if (w<0 || w>=size || ids.size()>=2000000) return 2;
        if (!ids.empty()) {
            int u=ids.back();
            if (w==u) ++self[w];
            else { after[u].push_back(w); before[w].push_back(u); }
        }
        if (!freq[w]++) order.push_back(w);
        ids.push_back(w);
    }
    sort(order.begin(),order.end(),[&](int x,int y) {
        return freq[x]==freq[y] ? x<y : freq[x]>freq[y];
    });
    for (size_t i=0; i<order.size(); ++i) cl[order[i]]=i%a;
    auto rebuild=[&]() {
        Table t;
        for (size_t i=1; i<ids.size(); ++i) {
            int l=cl[ids[i-1]], r=cl[ids[i]];
            ++t.n[l][r]; ++t.left[l]; ++t.right[r];
        }
        return t;
    };
    Table t=rebuild();
    vector<double> f(ids.size()+1);
    for (size_t i=1; i<f.size(); ++i) f[i]=i*log2(double(i));
    auto delta=[&](int n,int k) { return f[n+k]-f[n]; };
    for (int pass=0; pass<6; ++pass) {
        int moved=0;
        for (int w : order) {
            Row l{},r{};
            for (int u : before[w]) ++l[cl[u]];
            for (int v : after[w]) ++r[cl[v]];
            int nl=self[w]+int(after[w].size()), nr=self[w]+int(before[w].size());
            auto change=[&](int c,int sign) {
                for (int d=0; d<a; ++d) {
                    t.n[d][c]+=sign*l[d];
                    t.n[c][d]+=sign*r[d];
                }
                t.n[c][c]+=sign*self[w];
                t.left[c]+=sign*nl; t.right[c]+=sign*nr;
            };
            int old=cl[w];
            change(old,-1);
            auto score=[&](int c) {
                double s=delta(t.n[c][c],l[c]+r[c]+self[w]);
                for (int d=0; d<a; ++d) if (d!=c) {
                    s+=delta(t.n[d][c],l[d]);
                    s+=delta(t.n[c][d],r[d]);
                }
                return s-delta(t.left[c],nl)-delta(t.right[c],nr);
            };
            int best=old;
            double gain=score(old);
            for (int c=0; c<a; ++c) {
                double g=score(c);
                if (g>gain) { gain=g; best=c; }
            }
            moved+=old!=best;
            change(best,1);
            cl[w]=best;
        }
        auto z=rebuild();
        if (z.n!=t.n || z.left!=t.left || z.right!=t.right) return 3;
        double objective=0;
        for (int c=0; c<a; ++c) {
            for (int d=0; d<a; ++d) objective+=f[t.n[c][d]];
            objective-=f[t.left[c]]+f[t.right[c]];
        }
        cerr<<moved<<" "<<setprecision(17)<<objective<<"\n";
        if (!moved) break;
    }
    int buf=0, n=0;
    for (int c : cl) {
        buf|=c<<n; n+=bits;
        if (n>=8) { cout.put(buf&255); n-=8; buf>>=8; }
    }
    return !cout || cin.bad() || n;
}
