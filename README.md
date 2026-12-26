<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./assets/hensmth-dark.gif" />
    <source media="(prefers-color-scheme: light)" srcset="./assets/hensmth-light.gif" />
    <img src="./assets/hensmth-dark.gif" alt="HENSMTH — tokenize('hensmth')" width="100%" />
  </picture>
</div>

### Henry Smith — Applied AI Engineer

I build AI systems for LoRA training, repo-level RAG and local inference. Applied AI Engineer at RICOH, working on repo-level RAG, MCP context tooling and AI-assisted onboarding workflows for the native workplace platform.

#### Selected Public Work

- **[NullSpace-LoRA (`v2.0.0`)](https://github.com/hensmth/nullspace-lora)** — 186-line LoRA null-space KL-drift limiter for PyTorch/PEFT and Apple MLX: `3.79×–5.61×` lower non-maths OOD KL vs LoRI-D at `β_KL = 0`, `7.06–11.43 s` calibration, `<1 MiB` projector cache (`802.44 KiB` vs `101.51 MiB` on Qwen2.5-7B [`129.5×`]; `917.08 KiB` vs `104.01 MiB` on Llama-3.1-8B [`116.1×`]) and `<=1.08%` step overhead. [Write-up](https://www.hensmth.com/work/nullspace-lora/) · [Preprint PDF](https://github.com/hensmth/nullspace-lora/releases/download/v2.0.0/main_preprint.pdf) · [Hugging Face Collection](https://huggingface.co/collections/hensmth/nullspace-lora-v200-6b2d71e934182e51fadb858a) *(MIT code · CC BY 4.0 paper · Apache-2.0 Qwen, Meta Llama 3.1 and DeepSeek-licensed Lean 4 artefacts · Built with Llama.)*
- **[SteadyPicker (`v0.2.0`, experimental)](https://github.com/hensmth/steady-picker)** — Offline pure-Go (`CGO_ENABLED=0`) CLI and library embedding a `1.51 MiB` quantised INT8 Transformer for quota-aware video settings (`79.31%` 5-fold grouped-CV long-override precision across `29` accepted calls [`23/29`]; `8/8` sealed holdout at `0.80%` coverage; `passed: false` after failing `8/20` support and `32.825 ms` vs `30 ms` p95 latency gates) with SHA-256 provenance, SPDX SBOMs and GitHub attestations *(MIT code · CC-BY-4.0 model and dataset)*. [Write-up](https://www.hensmth.com/work/steady-picker/) · [Model Card](https://github.com/hensmth/steady-picker/blob/main/MODEL_CARD.md)

#### Links

[Portfolio](https://www.hensmth.com) · [Hugging Face](https://huggingface.co/hensmth) · [LinkedIn](https://www.linkedin.com/in/hensmth/) · [X (@hensmth)](https://x.com/hensmth)
