import os
import sys

print("=== STARTING DIAGNOSTIC TEST ===")
sys.stdout.flush()

model_path = "model/qwen2.5-1.5b-instruct-q4_k_m.gguf"

if not os.path.exists(model_path):
    print(f"❌ Error: File missing at '{model_path}'")
    sys.exit(1)

print(f"✅ Found model file ({os.path.getsize(model_path) / (1024**3):.2f} GB)")
print("🔄 Initializing llama.cpp with ultra-safe CPU settings...")
sys.stdout.flush()

try:
    from llama_cpp import Llama
    
    # Ultra-safe configuration for standard laptops
    llm = Llama(
        model_path=model_path,
        n_ctx=256,         # Tiny context window to eliminate memory pressure
        n_threads=2,       # Use only 2 cores to prevent thread freezing
        n_gpu_layers=0,    # Strictly force CPU processing (no graphics card)
        offload_kqv=False, # Disable memory offloading optimizations
        verbose=True       # Forces llama.cpp to output internal logs directly
    )
    
    print("⚡ Engine initialized! Running simple inference...")
    sys.stdout.flush()
    
    output = llm("Hello", max_tokens=10)
    print("\n=== SUCCESS ===")
    print(output["choices"][0]["text"])
    
except Exception as e:
    print(f"\n❌ CRASH DETECTED: {str(e)}")
    sys.stdout.flush()
