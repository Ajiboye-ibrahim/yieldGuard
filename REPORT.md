# Technical Report On YieldGuard

**Team ID:** YieldGuard
**Domain:** agriculture  
**Model:** qwen2.5-1.5b-instruct-q4_k_m.gguf

---

## Problem

<!-- What problem are you solving? Who is the target user? Why does this matter in an African context? -->

Describe the problem your model addresses, the target user group, and why running this model locally (offline, on consumer hardware) is important for this use case.

---

## Design Decisions

<!-- What model did you start from? Why that base model and quantization? What alternatives did you consider and reject? -->

- **Base model:** qwen2.5-1.5B-Instruct
- **Quantization:** GGUF Q4_K_M chosen for balance of quality and memory footprint
- **Alternatives considered:** Q5_0 exceeded 8 GB limit; Q2_K degraded output quality too aggressively

---

## Constraints

<!-- What hardware, connectivity, power, or data constraints shaped your choices? -->

- Target: 8 GB RAM, integrated GPU
- No GPU acceleration — pure CPU inference via llama.cpp
- Creating the fine tuning training data

---

## Benchmarks

<!-- What inference speed and memory numbers did you observe on your development machine? -->

| Metric              | Value                     |
| ------------------- | ------------------------- |
| Machine             | Intel64 Family 6 Model 78 |
| RAM at peak         | 1.3 GB                    |
| Time to first token | 16450ms                   |
| Generation speed    | 8.8 t/s                   |
| Thermal throttling  | false                     |

These are self-reported development benchmarks. Official scores are measured by the ADTC profiler on the standard evaluation machine.
