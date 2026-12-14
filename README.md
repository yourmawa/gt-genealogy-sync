# GT Genealogy Sync

Daily catalog updates for [GT Genealogy](https://gentletechnologies.org/genealogy/). GitHub Actions runs at 03:17 UTC. Use **Actions → GT Genealogy Sync → Run workflow** for a manual refresh.

The collector retrieves Epoch AI's language, text and multimodal model records, two mapped Hugging Face model cards and a rotating set of explicitly linked repositories. Attribution: [Epoch AI model data](https://epoch.ai/data/ai-models-documentation), adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Hugging Face metadata links back to each original repository. Catalog leads enter Evidence review. Verified connections stay in the separately maintained atlas.

The first run seeds the original public atlas and change log using pinned SHA-256 digests. Subsequent builds use the previous successful snapshot. A single fast-forward commit publishes the validated catalog and localized journals together. A failed run leaves the previous release available. No external API keys or model inference are needed.
