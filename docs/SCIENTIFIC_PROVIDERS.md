# Scientific providers

Fresh managed installs enable ToolUniverse, PubMed, ClinicalTrials.gov, Open Targets, and
g:Profiler in the main profile. They use reviewed tool lists and require no separate sign-in.

To set up one provider, open `/capabilities` → **MCP connections**, select the provider, and choose **Set up connection**. Use `/capabilities setup` or **Set up missing defaults** at the list level to review multiple providers together. Approve discovery, select tools, and save. Open a new conversation to use newly selected tools. The MCP connection choices are also available in `/create_profile` and `/update_profile`. Inspecting the catalog contacts no provider.

| Provider | Setup and permissions | What you can do |
| --- | --- | --- |
| [g:Profiler](https://biit.cs.ut.ee/gprofiler/page/apis) | Free public service. SCI starts a bundled local MCP adapter, with one named tool that sends human gene IDs to g:Profiler. | Run over-representation analysis against GO and Reactome for public human gene lists. Pass the tested background when available. Results include g:SCS-adjusted p-values and the provider’s data version. |
| [OpenAlex](https://help.openalex.org/access/connector/) | Official remote MCP. The profile owner signs in through the browser, then selects `search_works` and/or `get_work`. OpenAlex applies that account’s [allowance and billing settings](https://help.openalex.org/access/pricing/). | Search publications by topic and filters, and verify individual records by OpenAlex ID, DOI, PMID, or PMCID. Use the Literature Search skill for evidence review. |
| [Open Targets](https://platform-docs.opentargets.org/data-access/model-context-protocol) | Official hosted MCP with no account required. SCI offers entity search, schema inspection, and single GraphQL queries. | Look up disease and drug annotations and retrieve evidence behind reported disease–target associations. |
| [ClinicalTrials.gov](https://clinicaltrials.gov/data-api/api) | SCI's bundled read-only MCP adapter uses the official public API with no account required. | Search studies by condition, phase, and recruitment status. Retrieve public protocol details, eligibility criteria, and planned outcomes by NCT ID. |
| [Corollary Labs](https://corollary-labs.com/developers/docs/mcp) | Official hosted catalog MCP with no account required. SCI offers catalog search and task categories. | Discover public scientific models, their licenses, and supported tasks. |
| [Hugging Face Hub](https://huggingface.co/docs/hub/agents-mcp) | Official hosted MCP with public repository details. SCI selects `hub_repo_details` only. | Inspect model cards, datasets, and repository metadata by Hub identifier. |
| [Tamarind Bio](https://app.tamarind.bio/api-docs/mcp-server) | Official hosted MCP. Enter your Tamarind key in the masked prompt. SCI saves the key and your reviewed tools in the active profile after confirmation. | Search the model catalog and list its supported modalities and function tags. |
| [BioMCP](https://biomcp.org/reference/mcp-server/) | Opt-in managed installation of pinned `biomcp-cli`. SCI offers the two public ClinGen tools `gene_cspec` and `variant_erepo`. | Look up ClinGen gene-specific criteria and expert-panel variant evidence. The executable can be reused by profiles in the same SCI installation. Tool selections are saved per profile. |
| [NVIDIA Literature](https://build.nvidia.com/nvidia/nemotron-3_5-rerank-8b) | Bundled adapter for NVIDIA Build's hosted Nemotron reranker. Select `nvidia_literature` in MCP setup, then reuse the profile's saved NVIDIA Build key or enter one in the masked prompt. SCI saves the key and your reviewed tool in the active profile after confirmation. | Rerank 2–20 public papers from PubMed, OpenAlex, or another literature source. The tool preserves the supplied citation IDs, titles, DOI, PMID, and links. |
| [NVIDIA RFD4-Proteina](https://build.nvidia.com/ipd/rfd4-proteina/apireference) | Bundled adapter for NVIDIA Build's hosted RFD4-Proteina trial API. Select `nvidia_rfd4_proteina` in MCP setup, then reuse the profile's saved NVIDIA Build key or enter one in the masked prompt. SCI saves the key and your reviewed tools in the active profile after confirmation. | Validate configs locally (`validate_rfd4_proteina_config`) and submit protein, enzyme, binder, and antibody designs (`generate_rfd4_proteina_designs`) to NVIDIA's hosted API. Returned mmCIF structures and `response_summary.json` are saved to the profile workspace outputs folder. |
| [Hugging Face SPECTER2](https://huggingface.co/allenai/specter2_base) | Reference for literature embeddings. Check [Hugging Face inference pricing](https://huggingface.co/docs/inference-providers/main/pricing) for hosted access. | Review the model card and deployment options. |

Profile setup lists tools without running an enrichment or literature search. Review the provider’s sign-in scopes in the browser. A successful OpenAlex sign-in may persist in the owning profile if you cancel an existing profile’s connection setup afterward. Tool permissions are published only when you save. A new profile’s credentials are staged privately during creation.

After browser approval reaches SCI, the tool selection menu opens automatically.
On SSH, if the browser cannot reach the callback, paste the full redirect URL
into SCI's hidden OAuth prompt. Select the tools, choose **Done**, then save
the provider setup.

For Tamarind Bio, choose **Set up connection** on the **tamarind** details page. Get your key
from [Tamarind API Credentials](https://app.tamarind.bio/api-docs/api-key).
Approve discovery, select the catalog tools, and confirm the save. Reopen SCI
in the same profile and start a new conversation to use them.

NVIDIA Literature uses the profile's NVIDIA Build key, saved by its setup prompt or `/login`, through an
environment reference. Discovery lists the tool without calling NVIDIA.
Each reranking call sends the query and public titles and abstracts to NVIDIA.
Use public research material. NVIDIA Build lists the endpoint for trial use,
and the returned logit measures relevance to the query.

NVIDIA RFD4-Proteina exposes `validate_rfd4_proteina_config` (local-only check, 0 network calls) and
`generate_rfd4_proteina_designs` (submits to NVIDIA's hosted trial API and saves returned mmCIF files
into `<workspace>/outputs/nvidia-rfd4-proteina/`). Discovery and validation do not contact NVIDIA;
generation sends the supplied structure and request body to NVIDIA with `NVCF-POLL-SECONDS: 300`.
NVIDIA's pages state that the hosted endpoint is a trial service governed by the NVIDIA API Trial
Service Terms of Use, and they give no rate limit or service commitment. The profile keeps one NVIDIA
key: `/login`, NVIDIA Literature and this connection all read `NVIDIA_API_KEY`, so a replacement key
entered here replaces the profile's NVIDIA key. The Boltzmann job `rfd4_proteina_agent` is a separate
deployment with its own contract.

To pause or restore a saved connection, open `/capabilities` → **MCP connections**,
select the connection, and choose **Disable connection** or **Enable connection**.
The switch applies to the current profile and keeps the saved tool selection and
sign-in. Profile toolset restrictions still apply. SCI uses its existing MCP
reload setting. If the current session does not reload, reopen SCI to apply
the change.

Use **Skills**, **Tools**, and **Plugins** in `/capabilities` to review the
active profile’s other capabilities. Skills switch individually. Built-in
tools switch by toolset, and individual entries show their owning toolset.
Installed plugins use SCI's existing permission and dependency setup.
Skill, toolset, and plugin changes load with `/new`. Use `/model` or
`/login` to manage language model providers.

## Example requests

- Use g:Profiler to run GO cellular-component enrichment for the public human reference genes RPL3, RPL4, RPL5, and RPL6. Report the adjustment method and use the provider’s default background.
- Use OpenAlex to find five open-access reviews on osteoarthritis rehabilitation. Verify the DOI and publication year for each.
- Use Open Targets to look up osteoarthritis and cite the matching disease record.
- Use ClinicalTrials.gov to find up to five recruiting phase 3 osteoarthritis studies. Include each NCT ID and study link.
- Use Corollary to find catalog entries for chemical informatics libraries and list their licenses.
- Use Hugging Face Hub MCP to check the license and tags of `allenai/specter2_base`.
- Use Tamarind Bio to list its catalog modalities and find entries for small-molecule property prediction.
- Find eight public papers on osteoarthritis rehabilitation in PubMed. Use NVIDIA Literature to rerank their titles and abstracts for evidence on exercise adherence. Keep their original PMIDs and links.
- Use NVIDIA RFD4-Proteina to generate one 40-residue de novo monomer with `thinking_medium` recycling and save the resulting mmCIF structure in workspace outputs.
