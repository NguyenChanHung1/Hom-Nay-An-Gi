# Source before running GPU scripts: Triton (used by vLLM / torch.compile) compiles a small C
# module and needs Python.h, which the system Python 3.11 here does not ship.
# Take the headers from a uv-managed CPython 3.11 (install one with: uv python install 3.11).
H=$(ls -d "$HOME"/.local/share/uv/python/cpython-3.11*/include/python3.11 2>/dev/null | tail -1)
[ -f /usr/local/include/python3.11/Python.h ] && H=/usr/local/include/python3.11
[ -n "$H" ] && export CPATH="$H${CPATH:+:$CPATH}"
# FlashInfer's JIT sampler fails to link (no unversioned libcudart.so in the pip CUDA wheels);
# vLLM falls back to its PyTorch sampler.
export VLLM_USE_FLASHINFER_SAMPLER=0
