# Repeating the Doppler matrix test

Run **bash verify.sh** with Python 3.11 or newer for the file and result audit. Add **WITH_TENSORS=1** with NumPy, C11 and Node.js 22 to reconstruct every CPU oracle, the six packet digests, and the JavaScript decoder and tree checks. The replay traces contain roots and counts. Only execution of the original comparison checks every word on the device.

The first launch reached the host code but stopped before opening the software device. I had copied the end of the shader digest into the expected loader digest. The actual file on Jupiter and the [pinned Doppler source](https://github.com/clocksmith/doppler/blob/d30bf4ae189ca256f5da8043f554337b4b9cfad6/src/gpu/weight-buffer.js) independently gave dd7337d2124c64a87b176c3da98113e39a6a43fe2dd3ca5c7207ff4206867edb. I corrected the assertion and included hidden initial-state filenames in temporary cleanup. No kernel, input, oracle or judgment changed.

For a full replay use Linux with Mesa llvmpipe, libvulkan, the lvp_icd.json driver file, GCC, Python and NumPy, Node.js 22 and webgpu 0.4.0. Export STUDY as the absolute path to projects/self_transform, WEBGPU_DIR as the local package directory and DOPPLER_DIR as the Doppler checkout with the pinned loader. Use an empty directory. The harness forces the software ICD, checks the adapter and rejects a hardware device.

~~~sh
d="$STUDY/inkling_warp_v12/doppler"
cp "$d"/{PLAN.md,device12.mjs,generate12.py,pair12.wgsl,parse12.mjs,test_device.mjs,start.sh,lock.sh,expected.json,LOCK.sha256} .
cp "$d"/../lifts/{pair.c,program12.py,cycle.inc} .
cp "$STUDY"/inkling_warp_v9/switch/merkle_sha256.wgsl .
bash start.sh
~~~

Check every assertion and the finished event. Wall times vary. To run the offline scorer on a new event log use a copy of this source tree and replace only the event log, then run **python3 -B audit_device.py**. Keep the archived log for comparisons.
