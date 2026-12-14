/* Enumerate binary pair observations. No measurements or editor code. */
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>

using namespace std;
using Planes=array<int,6>;
using Triple=array<int,3>;
using Action=array<int,35>;
using Fibers=array<array<int,4>,6>;
static vector<Triple> deck,forms;
static vector<Action> group;
static int binomial[41][7],ranked[1<<16];
static vector<uint8_t> seen;
static vector<int> moveset;
static void need(bool ok){if(!ok)throw runtime_error("certificate");}
static int inner(int a,int b){return __builtin_parity((unsigned)(a&b));}

static void init(){
    for(int i=0;i<=40;i++){
        binomial[i][0]=1;
        for(int j=1;j<=6 && j<=i;j++)binomial[i][j]=binomial[i-1][j]+binomial[i-1][j-1];
    }
    seen.resize(binomial[40][6]);
    for(int i=1;i<=15;i++)for(int j=i+1;j<=15;j++)if((i^j)>j){
        Triple p={i,j,i^j};
        int mask=(1<<i)|(1<<j)|(1<<(i^j));
        ranked[mask]=(int)deck.size()+1;
        deck.push_back(p);
        Triple m={};int u=0;
        for(int k=1;k<=15;k++)if(!(inner(k,i)||inner(k,j)))m.at(u++)=k;
        need(u==3);forms.push_back(m);
    }
    need(deck.size()==35);
    for(int a=1;a<16;a++)for(int b=1;b<16;b++)for(int c=1;c<16;c++)for(int d=1;d<16;d++){
        int map[16]={},used=0;
        for(int x=0;x<16;x++){
            int i=(x&1?a:0)^(x&2?b:0)^(x&4?c:0)^(x&8?d:0);
            used|=map[x]=1<<i;
        }
        if(used!=65535)continue;
        Action g;
        for(int i=0;i<35;i++){
            auto p=deck[i];
            g[i]=ranked[map[p[0]]|map[p[1]]|map[p[2]]]-1;
            need(g[i]>=0);
        }
        group.push_back(g);
    }
    need(group.size()==20160);
    for(int r=0;r<4096;r++)if(!(r&(r>>1)&1365))moveset.push_back(r);
    need(moveset.size()==729);
}

static int rank_plane(const Planes& p){
    int r=0;
    for(int i=0;i<6;i++)r+=binomial[p[i]+i][i+1];
    return r;
}
static int visit(const Planes& p){
    int total=0;
    for(auto& g:group){
        Planes q;
        for(int i=0;i<6;i++)q[i]=g[p[i]];
        sort(q.begin(),q.end());
        int k=rank_plane(q);
        if(!seen[k]){seen[k]=1;++total;}
    }
    return total;
}
static int failure(const Fibers& f,int i,int left,int past){
    if(!left)return past;
    if(i==6)return -1;
    for(int a=0;a<4;a++){
        int witness=failure(f,i+1,left&~f[i][a],past|(a<<(2*i)));
        if(witness>=0)return witness;
    }
    return -1;
}
static void check(const Planes& p){
    if(seen[rank_plane(p)])return;
    int orbit=visit(p);
    need(orbit>0);
    for(int i:p)cout<<i<<'\t';
    cout<<orbit<<'\t';
    Fibers f={};
    for(int i=0;i<6;i++)for(int x=0;x<16;x++){
        auto v=forms[p[i]];
        f[i][inner(x,v[0])+2*inner(x,v[1])]|=1<<x;
    }
    int both=65535;
    for(auto& b:f)both&=b[0];
    if(both!=1){cout<<"-2\n";return;}
    int bad=failure(f,0,65535,0);
    if(bad>=0){cout<<bad<<'\n';return;}
    cout<<"-1";
    int best=9999,idx=-1;
    for(int z=0;z<729;z++){
        int seed=z;
        array<int,16> code={};
        for(int i=0;i<6;i++){
            auto v=forms[p[i]];int u=seed%3;seed/=3;
            for(int x=0;x<16;x++){
                int letter=inner(x,v[u])+2*inner(x,v[(u+1)%3]);
                code[x]|=letter<<(i*2);
            }
        }
        array<int16_t,4096> ids;
        ids.fill(-1);
        int next=0;
        for(int a=0;a<4096;a++)if(ids[a]<0){
            for(int y:code)ids[a^y]=next;
            ++next;
        }
        need(next==256);
        array<int,256> distance;
        distance.fill(7);
        for(int m:moveset){
            int& d=distance[ids[m]];
            d=min(d,__builtin_popcount((unsigned)m));
        }
        int total=0;
        for(int r:distance){need(r<7);total+=r;}
        if(total<best){best=total;idx=z;}
    }
    cout<<'\t'<<best<<'\t'<<idx<<'\n';
}
static void generate(Planes& p,int i,int bound){
    if(i<0){check(p);return;}
    for(int j=0;j<=bound;j++){p[i]=j;generate(p,i-1,j);}
}

int main(){
    init();
    Planes p={};
    generate(p,5,34);
    need(count(seen.begin(),seen.end(),1)==binomial[40][6]);
}
