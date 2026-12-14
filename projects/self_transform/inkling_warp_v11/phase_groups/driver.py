"""Generate the input-parameterized main for the earlier C++ partial-product traversal."""
from pathlib import Path
src=Path('../phase_four/products.cpp').read_text().split('int main(){')[0]
print(src)
print(r"""
int main(){
    for(int group=0;group<14;group++){
        for(int x=0;x<16;x++)for(int y=0;y<16;y++){
            int &j=table[x][y];
            if(!(cin>>j)||j<0||j>=16||(!x&&j!=y)||(!y&&j!=x))fail();
        }
        for(int x=0;x<16;x++)for(int y=0;y<16;y++)for(int z=0;z<16;z++)
            if(table[table[x][y]][z]!=table[x][table[y][z]])fail();
        for(int m=0;m<16;m++){
            if(__builtin_popcount(m)<2)continue;
            if(group<5&&m!=12&&m!=14&&m!=15)continue;
            init(m);masks[0][0]=1;prodtable[0][0]=0;
            recurse(0,1,1,true);
            for(int q=0;q<=1;q++){
                Result &s=q?free_map:affine;
                if(!s.count)fail();
                cout<<group<<' '<<m<<' '<<q<<' '<<s.count<<' '<<s.best[0]<<' '<<s.best[1]
                   <<s.generators[0]<<s.generators[1]<<'\n';
            }
        }
    }
    int more;
    if(cin>>more)fail();
    return 0;
}
""")
