// Direct enumeration of admissible column products. No model data.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
using namespace std;
struct Bits {
    uint64_t lo=0,hi=0;
    void add(int i){if(i<64)lo|=uint64_t(1)<<i;else hi|=uint64_t(1)<<(i-64);}
    int size() const{return __builtin_popcountll(lo)+__builtin_popcountll(hi);}
    Bits meet(Bits b) const{return {lo&b.lo,hi&b.hi};}
};
[[noreturn]] void fail(){cerr<<"invalid group certificate\n";exit(2);}
int table[16][16];
int shape[4],prefix[5];
struct Result{
    uint64_t count=0;
    int best[2]={100000,100000};
    string generators[2];
    void add(int u,int v,uint64_t n,const int a[],const int b[]){
        count+=n;
        if(u>=best[0]&&v>=best[1])return;
        ostringstream s;
        for(int j=0;j<4;j++)s<<' '<<a[j]<<' '<<b[j];
        if(u<best[0]){best[0]=u;generators[0]=s.str();}
        if(v<best[1]){best[1]=v;generators[1]=s.str();}
    }
};
int a[4],b[4],d[81][4],prodtable[5][81];
Bits missed[81][4],mass[5],all;
Result affine,free_map;
void init(int bits){
    prefix[0]=1;
    for(int i=0;i<4;i++){
        shape[i]=2+((bits>>i)&1);
        prefix[i+1]=prefix[i]*shape[i];
    }
    all={};for(auto &v:mass)v={};
    for(int i=0;i<prefix[4];i++){
        int m=0;
        for(int j=0;j<4;j++){
            d[i][j]=i/prefix[j]%shape[j];
            if(shape[j]==3&&d[i][j]==1)m++;
        }
        mass[m].add(i);all.add(i);
    }
    for(int i=0;i<prefix[4];i++){
        for(auto &v:missed[i])v={};
        for(int k=0;k<prefix[4];k++){
            int u=0;
            for(int j=0;j<4;j++){
                int delta=abs(d[i][j]-d[k][j]);u+=delta>1?9:delta;
            }
            for(int r=0;r<4;r++)if(u>r)missed[i][r].add(k);
        }
    }
    affine=Result{};free_map=Result{};
}
void tally(uint64_t multiplicity,bool linear){
    Bits avail[16][4];
    for(auto &entry:avail)for(auto &v:entry)v=all;
    for(int i=0;i<prefix[4];i++){
        int v=prodtable[4][i];
        for(int r=0;r<4;r++)avail[v][r]=avail[v][r].meet(missed[i][r]);
    }
    int u=0,v=0;
    for(auto &entry:avail)for(Bits z:entry){
        u+=z.size();
        for(int j=0;j<5;j++)v+=z.meet(mass[j]).size()*(1<<j);
    }
    free_map.add(u,v,multiplicity,a,b);
    if(linear)affine.add(u,v,multiplicity,a,b);
}
int masks[5][16];
void recurse(int j,int corners,uint64_t multiplicity,bool linear){
    if(j==4){tally(multiplicity,linear);return;}
    // Each old corner has a set S of distinct reachable products. Extending
    // with endpoint h is injective exactly when S and S h are disjoint.
    int ext[16][16]={},n=0,valid[16];
    for(int h=1;h<16;h++){
        bool ok=true;
        for(int k=0;k<corners;k++){
            int base=masks[j][k],shift=0;
            for(int z=base;z;z&=z-1)shift|=1<<table[__builtin_ctz(z)][h];
            if(shift&base){ok=false;break;}
            ext[h][k]=shift|base;
        }
        if(ok)valid[n++]=h;
    }
    bool ternary=shape[j]==3;
    int span=prefix[j];
    for(int h=0;h<n;h++){
        a[j]=valid[h];
        for(int l=h;l<(ternary?n:h+1);l++){
            b[j]=ternary?valid[l]:0;
            int nc=corners;
            for(int k=0;k<corners;k++){
                masks[j+1][k]=ext[a[j]][k];
                if(h!=l)masks[j+1][nc++]=ext[b[j]][k];
            }
            for(int k=0;k<span;k++){
                int top=prodtable[j][k],endpoint=table[top][a[j]];
                prodtable[j+1][k]=ternary?endpoint:top;
                prodtable[j+1][k+span]=ternary?top:endpoint;
                if(ternary)prodtable[j+1][k+2*span]=table[top][b[j]];
            }
            recurse(j+1,nc,multiplicity*(1+(h!=l)),linear&&(!ternary||!table[a[j]][b[j]]));
        }
    }
}
void law(int k){
    const vector<vector<int>> sizes={{16},{8,2},{4,4},{4,2,2},{2,2,2,2}};
    for(int x=0;x<16;x++)for(int y=0;y<16;y++){
        int v=0,radix=1;
        if(k==5)v=(x+y)%4+4*((x/4+(x%2?-(y/4):y/4)+4)%4);
        else for(int m:sizes[k]){
            v+=((x/radix+y/radix)%m)*radix;
            radix*=m;
        }
        table[x][y]=v;
    }
    for(int x=0;x<16;x++)for(int y=0;y<16;y++)for(int z=0;z<16;z++)
        if(table[table[x][y]][z]!=table[x][table[y][z]])fail();
}
int main(){
    for(int group=0;group<6;group++){
        law(group);
        for(int m=0;m<16;m++){
            if(__builtin_popcount(m)<2)continue;
            if(group!=5&&m!=12&&m!=14&&m!=15)continue;
            init(m);masks[0][0]=1;prodtable[0][0]=0;
            recurse(0,1,1,true);
            for(int u=0;u<=1;u++){
                Result &s=u?free_map:affine;
                if(!s.count)fail();
                cout<<group<<' '<<m<<' '<<u<<' '<<s.count<<' '<<s.best[0]<<' '<<s.best[1]
                    <<s.generators[0]<<s.generators[1]<<'\n';
            }
        }
    }
}
