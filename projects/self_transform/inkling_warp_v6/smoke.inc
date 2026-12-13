 log({type:'done',end:check()});
}finally{await session?.close();await gpu.close()}
