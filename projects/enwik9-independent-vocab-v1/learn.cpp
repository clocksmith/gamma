// Training-only D1/D2. Sparse active pairs, in-place replacement and cached f.
// "ref" instead rebuilds all unigram and pair counts, scanning every possible pair.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <string>
#include <unordered_set>
#include <vector>
using namespace std;

static void le(int n) { cout.put(n & 255).put(n >> 8); }

int main(int argc, char **argv) {
    if (argc != 3) return 1;
    string kind = argv[1];
    bool mdl = kind != "D1", ref = kind == "ref";
    int v = stoi(argv[2]);
    if ((mdl && !ref && kind != "D2") || v < 256 || v > (ref ? 1024 : 8192)) return 1;
    vector<int> ids, freq(v), count(v*v), active, merges;
    vector<string> words;
    unordered_set<string> used;
    for (int i=0; i<256; ++i) words.emplace_back(1, char(i));
    for (int ch; (ch=cin.get()) != EOF;) {
        if (ids.size() >= 2000000) return 2;
        ++freq[ch];
        ids.push_back(ch);
    }
    vector<double> f(ids.size()+1);
    for (size_t i=1; i<f.size(); ++i) f[i] = i*log2(double(i));
    for (int t=256; t<v; ++t) {
        int n = int(ids.size());
        if (ref) {
            fill(freq.begin(),freq.end(),0);
            fill(count.begin(),count.end(),0);
            int run = 0;
            for (int i=0; i<n; ++i) {
                ++freq[ids[i]];
                run = i && ids[i] == ids[i-1] ? run+1 : 1;
                if (i+1<n && (ids[i]!=ids[i+1] || (run&1))) ++count[ids[i]*v+ids[i+1]];
            }
        } else {
            active.clear();
            for (int i=0,j; i<n; i=j) {
                int a = ids[i];
                for (j=i+1; j<n && ids[j]==a; ++j) {}
                if (j-i>1) {
                    int p=a*v+a;
                    if (!count[p]) active.push_back(p);
                    count[p]+=(j-i)/2;
                }
                if (j<n) {
                    int p=a*v+ids[j];
                    if (!count[p]++) active.push_back(p);
                }
            }
        }
        int best=-1, hits=0;
        double gain=0;
        string literal;
        int size = ref ? v*t : int(active.size());
        for (int i=0; i<size; ++i) {
            int p=ref ? i : active[i], c=count[p];
            count[p]=0;
            if (c<2 || (!mdl && c<hits)) continue;
            int a=p/v, b=p%v;
            if (words[a].size()+words[b].size()>16) continue;
            double g=c;
            if (mdl) {
                int x=freq[a], y=freq[b];
                g = a==b ? f[n]-f[n-c]-f[x]+f[x-2*c]+f[c]-32 :
                            f[n]-f[n-c]-f[x]-f[y]+f[x-c]+f[y-c]+f[c]-32;
                if (g<=0 || g<gain || (g==gain && c<hits)) continue;
            }
            string s=words[a]+words[b];
            if (used.count(s)) continue;
            if (g==gain && c==hits && (s>literal || (s==literal && p>=best))) continue;
            best=p; hits=c; gain=g; literal=s;
        }
        if (best<0) break;
        int a=best/v, b=best%v, out=0;
        for (int i=0; i<n; ++i) {
            if (ids[i]==a && i+1<n && ids[i+1]==b) { ids[out++]=t; ++i; }
            else ids[out++]=ids[i];
        }
        if (n-out!=hits) return 3;
        ids.resize(out);
        freq[a]-=hits; freq[b]-=hits; freq[t]=hits;
        merges.push_back(a); merges.push_back(b);
        words.push_back(literal);
        used.insert(literal);
    }
    le(int(words.size()));
    for (int x : merges) le(x);
    return !cout || cin.bad();
}
