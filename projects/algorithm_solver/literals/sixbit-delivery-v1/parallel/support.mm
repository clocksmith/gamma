// Native W2 digram document support. CPU_ONLY builds as ordinary C++ without Metal.
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <vector>
#ifndef CPU_ONLY
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#endif

using U = uint32_t;
using Clock = std::chrono::steady_clock;
using Words = std::vector<U>;

struct Corpus {
    U docs, alphabet, symbols;
    Words offsets, text;

    explicit Corpus(const char* input) {
        std::ifstream file(input, std::ios::binary);
        auto read = [&](U* out, size_t n) {
            if (!file.read(reinterpret_cast<char*>(out), n * sizeof(U)))
                throw std::runtime_error("truncated input");
        };
        U header[3];
        read(header, 3);
        docs = header[0]; alphabet = header[1]; symbols = header[2];
        if (!docs || docs > 100000 || !alphabet || alphabet > 2048 || symbols > 100000000)
            throw std::runtime_error("unexpected corpus dimensions");
        offsets.resize(docs + 1); text.resize(symbols);
        read(offsets.data(), offsets.size()); read(text.data(), text.size());
        if (offsets.front() || offsets.back() != symbols || !std::is_sorted(offsets.begin(), offsets.end()) ||
            std::any_of(text.begin(), text.end(), [&](U ch) { return ch >= alphabet; }) || file.peek() != EOF)
            throw std::runtime_error("invalid corpus");
    }
};

#ifdef CPU_ONLY
struct Engine {
    explicit Engine(const Corpus&) {}
    Words count(const Corpus& c) {
        // Every distinct digram increments its counter at most once in each document.
        Words support(c.alphabet*c.alphabet), last_seen(support.size(), std::numeric_limits<U>::max());
        for (U doc = 0; doc < c.docs; ++doc) {
            for (U i = c.offsets[doc] + 1; i < c.offsets[doc+1]; ++i) {
                U gram = c.text[i-1] * c.alphabet + c.text[i];
                if (last_seen[gram] != doc) { last_seen[gram] = doc; ++support[gram]; }
            }
        }
        return support;
    }
};
#else
struct Engine {
    id<MTLDevice> device;
    id<MTLCommandQueue> queue;
    id<MTLComputePipelineState> pipeline;
    double gpu_ms = 0;

    explicit Engine(const Corpus&) {
        device = MTLCreateSystemDefaultDevice();
        if (!device) throw std::runtime_error("no physical Metal device");
        queue = [device newCommandQueue];
        NSString* code = @R"metal(
#include <metal_stdlib>
using namespace metal;
kernel void owners(device const uint* text [[buffer(0)]],
                   device const uint* offsets [[buffer(1)]],
                   device atomic_uint* output [[buffer(2)]],
                   constant uint2& dims [[buffer(3)]],
                   uint2 xy [[thread_position_in_grid]]) {
    uint doc = xy.y, i = offsets[doc] + xy.x;
    if (i + 1 >= offsets[doc+1]) return;
    uint gram = text[i] * dims.x + text[i+1];
    atomic_fetch_or_explicit(output + gram * dims.y + doc/32, 1u << (doc%32), memory_order_relaxed);
}
)metal";
        NSError* error = nil;
        id<MTLLibrary> lib = [device newLibraryWithSource:code options:nil error:&error];
        if (!lib) throw std::runtime_error(error.localizedDescription.UTF8String);
        pipeline = [device newComputePipelineStateWithFunction:[lib newFunctionWithName:@"owners"] error:&error];
        if (!pipeline || !queue) throw std::runtime_error("failed to initialise GPU pipeline");
    }

    Words count(const Corpus& c) {
        U dims[] = {c.alphabet, (c.docs+31)/32};
        size_t pairs = size_t(c.alphabet)*c.alphabet;
        size_t nbytes = pairs*dims[1]*sizeof(U);
        id<MTLBuffer> input = [device newBufferWithBytes:c.text.data() length:c.text.size()*sizeof(U)
                                                    options:MTLResourceStorageModeShared];
        id<MTLBuffer> offsets = [device newBufferWithBytes:c.offsets.data() length:c.offsets.size()*sizeof(U)
                                                    options:MTLResourceStorageModeShared];
        id<MTLBuffer> masks = [device newBufferWithLength:nbytes options:MTLResourceStorageModeShared];
        if (!input || !offsets || !masks) throw std::runtime_error("GPU allocation failed");
        std::memset(masks.contents, 0, nbytes);
        id<MTLCommandBuffer> buf = [queue commandBuffer];
        id<MTLComputeCommandEncoder> enc = [buf computeCommandEncoder];
        [enc setComputePipelineState:pipeline];
        [enc setBuffer:input offset:0 atIndex:0];
        [enc setBuffer:offsets offset:0 atIndex:1];
        [enc setBuffer:masks offset:0 atIndex:2];
        [enc setBytes:dims length:sizeof(dims) atIndex:3];
        U longest = 0;
        for (U i=0; i<c.docs; ++i) longest = std::max(longest, c.offsets[i+1]-c.offsets[i]);
        [enc dispatchThreads:MTLSizeMake(std::max(1u, longest), c.docs, 1)
            threadsPerThreadgroup:MTLSizeMake(pipeline.threadExecutionWidth, 1, 1)];
        [enc endEncoding]; [buf commit]; [buf waitUntilCompleted];
        if (buf.status != MTLCommandBufferStatusCompleted) throw std::runtime_error("GPU execution failed");
        gpu_ms = 1000.0*(buf.GPUEndTime-buf.GPUStartTime);
        auto* words = static_cast<const U*>(masks.contents);
        Words support(pairs);
        for (size_t i=0; i<pairs; ++i)
            for (U j=0; j<dims[1]; ++j) support[i] += __builtin_popcount(words[i*dims[1]+j]);
        return support;
    }
};
#endif

int main(int argc, char** argv) {
    if (argc != 4) return 2;
    try {
        auto start = Clock::now();
        Corpus corpus(argv[1]);
        Engine engine(corpus);
        int repeat = std::stoi(argv[3]);
        if (repeat <= 0) throw std::runtime_error("invalid repeat count");
        auto initialised = Clock::now();
        std::vector<double> times, gpu_times;
        Words result;
        for (int i=0; i<repeat; ++i) {
#ifndef CPU_ONLY
            @autoreleasepool {
#endif
            auto t = Clock::now();
            result = engine.count(corpus);
            times.push_back(std::chrono::duration<double,std::milli>(Clock::now()-t).count());
#ifndef CPU_ONLY
            gpu_times.push_back(engine.gpu_ms);
            }
#endif
        }
        std::ofstream out(argv[2], std::ios::binary);
        out.write(reinterpret_cast<const char*>(result.data()), result.size()*sizeof(U)); out.close();
        if (!out) throw std::runtime_error("cannot write support result");
        auto elapsed = std::chrono::duration<double,std::milli>(Clock::now()-start).count();
        auto median = [](std::vector<double> v) {
            std::sort(v.begin(),v.end());
            return (v[v.size()/2]+v[(v.size()-1)/2])/2;
        };
        std::cout << "{\"setup_ms\":" << std::chrono::duration<double,std::milli>(initialised-start).count()
                  << ",\"first_job_ms\":" << times.front() << ",\"process_work_ms\":" << elapsed;
        if (repeat>1) std::cout << ",\"warm_job_median_ms\":" << median({times.begin()+1,times.end()});
#ifndef CPU_ONLY
        std::cout << ",\"device\":\"" << engine.device.name.UTF8String << "\",\"gpu_median_ms\":" << median(gpu_times);
#endif
        std::cout << "}\n";
    } catch (const std::exception& err) { std::cerr << err.what() << "\n"; return 1; }
}
