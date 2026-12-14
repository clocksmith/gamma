#include <algorithm>
#include <array>
#include <iostream>
#include <cstdint>
using namespace std;
using Row=array<int,4>;
using Col=array<int,8>;
static int count_by_cost[4097];
static int count_all,best=4096;
static Row winner;
static Col basis;
void search(const Col &a) {
    Row s={};
    for(int i=0;i<8;i++)for(int j=0;j<4;j++)s[j]|=((a[i]>>j)&1)<<i;
    uint8_t d[256];
    for(int i=0;i<256;i++)d[i]=__builtin_popcount((unsigned)i);
    for(int code:s)
        for(int i=0;i<256;i++)d[i]=min((int)d[i],d[i^code]+1);
    int total=0;
    for(int i=0;i<256;i++)total+=d[i];
    if(total<best){best=total;winner=s;basis=a;}
    ++count_all;++count_by_cost[total];
}
void visit(Col &a,int j,int low) {
    if(j==8){search(a);return;}
    for(int k=low;k<16;k++){a[j]=k;visit(a,j+1,k);}
}
int main(){
    Col a={};
    visit(a,0,0);
    cout<<count_all<<" "<<best<<'\n';
    for(int v:basis)cout<<v<<" ";
    cout<<'\n';
    for(int v:winner)cout<<v<<" ";
    cout<<'\n';
    for(int i=0;i<=4096;i++)if(count_by_cost[i])cout<<i<<" "<<count_by_cost[i]<<'\n';
}
