# Technical Report On YieldGuard

**Team ID:** YieldGuard
**Domain:** agriculture  
**Model:** qwen2.5-1.5b-instruct-q5_k_m.gguf

---

## Problem

<!-- What problem are you solving? Who is the target user? Why does this matter in an African context? -->

YieldGuard addresses the critical challenge of food insecurity and crop loss faced by smallholder farmers in sub-Saharan Africa due to pests, diseases, and climate volatility. The target user group consists of rural farmers, agricultural extension workers, and localized cooperatives who often operate in remote areas with non-existent or unreliable internet access, making standard cloud-based AI tools completely inaccessible.

Running this system entirely locally on low-cost consumer hardware (8GB RAM, CPU-only) is vital for this use case because it guarantees zero-cost, 100% offline access to verified agricultural expertise. By bypassing data subscription costs and cellular infrastructure dependencies, YieldGuard delivers immediate, real-time diagnostic support directly in the field, enabling timely interventions that protect crop yields and safeguard local livelihoods.

---

## Design Decisions

<!-- What model did you start from? Why that base model and quantization? What alternatives did you consider and reject? -->

- **Base model:** qwen2.5-1.5B-Instruct
- **Quantization:** GGUF Q5_K_M chosen for balance of quality, accuracy and memory footprint
- **Alternatives considered:** Q4_k_M had a lower accuracy score compared to Q5_k_M with close range TPS; Q3_K_M output had a much lower accuracy

---

## Constraints

<!-- What hardware, connectivity, power, or data constraints shaped your choices? -->

- Target: 8 GB RAM, No integrated GPU
- No GPU acceleration — pure CPU inference via llama.cpp
- Accuracy score of each of the model benchmarked

---

## Benchmarks

<!-- What inference speed and memory numbers did you observe on your development machine? -->

| Metric              | Value                                              |
| ------------------- | -------------------------------------------------- |
| Machine             | Intel64 Family 6 Model 78 Stepping 3, GenuineIntel |
| RAM at peak         | 1400.31 GB                                         |
| Time to first token | 21447.35 ms                                        |
| Generation speed    | 8.16 t/s                                           |
| Thermal throttling  | false                                              |

These are self-reported development benchmarks. Official scores are measured by the ADTC profiler on the standard evaluation machine.
