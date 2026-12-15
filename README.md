# Microsoft Ignite 2026 | Foundry member services demo

A caller has moved, lost an ID card, and needs proof of coverage today. This demo shows how a team can transcribe the call, find two policies, draft an answer with sources, and check the result. A second example asks when an unclear message should go to a person instead of a queue.

**All messages, policies and voices are fictional.** The demo never looks up a member, sends a reply, issues a card or makes a benefits decision. Do not connect it to production data.

## Present from Microsoft IQ

Open the [17-slide PowerPoint](Ignite-2026-Foundry.pptx) at **slide 11** and follow the [read-aloud script for slides 11–17](Foundry%20-%20read%20aloud%20-%20slides%2011-17.txt). It introduces the lost ID card example without relying on earlier slides. Follow `[ACTION]` cues silently. The script includes Ignite links and is separate from the embedded notes.

Four interactive examples are PowerPoint-only: **5** Foundry FinOps, **9** multilingual speech, **11** Microsoft IQ, and **13** agent tools and permissions. The browser keeps its original 13 exercises. To switch from PowerPoint to the browser, use this mapping:

| PowerPoint slide | 1–4 | 6–8 | 10 | 12 | 14–17 |
| --- | --- | --- | --- | --- | --- |
| Browser exercise | 1–4 | 5–7 | 8 | 9 | 10–13 |

## Start in replay mode

1. Download the repository with **Code > Download ZIP** and extract it, or clone it. Keep the files together.
2. With Python 3.10+ installed, double-click **Start Demo.cmd** on Windows, or run `python present.py` from the project directory. No package install, Azure account or PowerPoint installation is needed for browser replay.
3. Open [Demo Guide.html](Demo%20Guide.html) locally on a second screen. It contains the timed walkthrough, a longer two-voice recording and the script for every slide. Read the plain text aloud; follow **[ACTION]** cues silently.

Share the browser with **Include sound** on. Use **F11** for full screen, the slide menu to jump, arrow keys to move, and **Home** or **End** to go to the first or last slide. Keep the launcher open. Press **Ctrl+C** there to stop the server.

| Where you present | What a click does |
| --- | --- |
| [PowerPoint](Ignite-2026-Foundry.pptx) | Runs embedded recorded examples on clients that support Office content blocks. Other viewers can show the embedded pictures or animated previews. No Azure demo requests. |
| Browser: **Replay only** or `?replay` | Uses the same self-contained examples and local calculations. Follow the PowerPoint button labels in the guide. |
| Browser: live mode | Explicit run buttons call the local Python presenter, which makes authenticated requests to your configured Azure services. Changing a threshold or sizing preset is still local. A failed request never silently switches to a recording. |

The server listens only on `127.0.0.1` and chooses a free port. If the browser does not open, use the address printed by the launcher. GitHub's file preview does not run the presentation.

## Five-minute walkthrough

Jump to browser exercise **7**. All numbers below refer to the browser. The script describes the recorded run; live wording, scores, models and timings can differ.

| Slide | Browser replay / live action | What to point out |
| --- | --- | --- |
| 7 | Play call, then Replay transcript / Transcribe | The caller moved, wants a digital card today and asks about delivery. |
| 8 | Replay search / Find policies, then A and B | Confirm the address first. The seven business days start **after mailing**, not at the time of the request. |
| 9 | With policies, then Without policies | Compare a draft citing `[A]` and `[B]` with one asking staff to verify missing details. |
| 10 | Replay comparison / Run both versions | The model and evidence stay the same. Only the instructions change. |
| 11 | Replay saved scores / Load saved scores | The two saved drafts cited 0/2 and 2/2 labels. One recorded call passed a separate task-completion check. These are not scores for the latest live reply. |
| 13 | Replay four cases / Run four cases, then 95% | On four recorded messages, raising the minimum from 80% to 95% changed wrong transfers from 1 to 0 and staff reviews from 1 to 2. This is not an accuracy estimate. |

For the full 12–15 minute version, start with the ambiguous paperwork message on **1**, compare model outputs on **2**, and test the 91% Claims score against two thresholds on **3**. On **4**, compare hourly GPU usage with token pricing. On **5**, draft a clarifying question. On **6**, compare Auto routing on two prompts. On **12**, inspect the 12 labeled examples and discuss instructions, fine-tuning and licensed weights.

## Optional live Azure setup

Use your own isolated demo resources and a [Foundry project](https://ai.azure.com/). Nothing is deployed by the launcher. The [Azure portal](https://portal.azure.com/) lists the resources under **Resource groups > your demo group > Overview**. Model deployments, agent versions, files and evaluations are in the associated Foundry project.

1. Install the [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli) and [sign in](https://learn.microsoft.com/cli/azure/authenticate-azure-cli-interactively) with an identity that has access to the selected subscription and resources. An editor sign-in alone is not sufficient.
2. Run `python -m pip install -r requirements.txt` with the Python interpreter used by the launcher.
3. Copy [demo.example.json](demo.example.json) to `demo.local.json` beside `present.py`. Use plain names and IDs, not URLs, keys or tokens. The local file is ignored by Git. Fill only the settings for the exercises you need.
4. Restart the launcher. A local configuration enables the live controls. Select **Replay** to stay on the same slide with stored results and **Switch to live** to return. Without a local file, live requests are disabled.

Python uses `AzureCliCredential` scoped to `subscription`. Tokens stay in Python. The browser can select only predefined exercises; it cannot send arbitrary prompts, files, microphone input or URLs. Use a dedicated demo identity with permission to run the selected models and agents, query the knowledge base, transcribe audio, read the selected reports and training file, and read subscription quota as applicable.

| Slides | Settings | Resource or behavior |
| --- | --- | --- |
| All live actions | `subscription` | Azure subscription ID accessible to the signed-in CLI identity. |
| 3, 5, 13 | `account`, `decision`; also `thinking` for 5 | Foundry account name and deployment names for Microsoft-Decision-1.1 and MAI-Thinking-1. The latter drafts a question, not a decision. |
| 4 | `region` | Azure region code for the Managed Compute quota query. Reads remaining Global and US Data Zone H100 limits. It does not reserve or start hardware. |
| 6 | `account` | Account with [Auto routing](https://learn.microsoft.com/azure/foundry/openai/concepts/model-router) available. Sends `model: "auto"` twice; both prompts can reach the same model. |
| 7, 9 | `speech` | Speech resource name with a custom subdomain and [MAI-Transcribe-2](https://learn.microsoft.com/azure/ai-services/speech-service/mai-transcribe) enhanced transcription support. Only the bundled 6.37-second clip is accepted. |
| 8, 9, 10 | `search`, `knowledge_base`, `knowledge_source` | Azure AI Search service name, knowledge base and search-index source, configured below. |
| 9, 10 | `account`, `project`, `agent` | Foundry project name and a prompt agent with versions `1` and `2` on the same model deployment. |
| 11 | `account`, `project`, `text_eval`, `text_run`, `audio_eval`, `audio_run` | Two completed evaluation/run pairs from your project. This button reads the item-level results, not a new evaluation. |
| 12 | `account`, `project`, `training_file` | Upload [ignite26-routing.jsonl](samples/ignite26-routing.jsonl) to Foundry for `fine-tune`. Wait for `processed`, then use the file ID. Four examples each are labeled `card`, `claim` and `review`. No model training is requested. |

### Policies and agent

Create a dedicated index such as `card-policies`. Use retrievable string fields `id` (key), `title` and `text`, with the latter two searchable. Load the two objects at `knowledge.docs` in [samples/replay.json](samples/replay.json), preserving keys `A` and `B`. Set a default semantic configuration with `title` as the title field and `text` as content. Create a search-index knowledge source, for example `card-source`, and add it to a knowledge base, for example `member-cards`. Enable access to [knowledge retrieval](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-retrieve) with the signed-in identity. The presenter requests extractive results and source data for both policies.

Create an ordinary prompt agent with no attached tools. Save two versions using the same chat model. Example instructions:

**Version 1:** Use only the supplied excerpts. Answer the member in one plain sentence of no more than 18 words. Do not take any action.

**Version 2:** Use only the supplied excerpts. Put the address check before a replacement request. Separate digital access from delivery. State what starts the delivery period. Cite each step with the supplied `[A]` or `[B]` label. If evidence is missing, ask staff to verify it rather than inventing a date. Do not take any action.

**With policies** runs Speech, queries Foundry IQ, then passes the returned text explicitly to version 2 via `agent_reference`. The agent does not retrieve documents on its own. **Without policies** sends the fixed question as text without excerpts. **Run both versions** reuses the same retrieved excerpts for both drafts. The on-slide word and citation checks are local and do not prove accuracy.

### Reproduce saved evaluations (optional, billable)

These steps are separate from presenting. Skip them if you only want replay or already have compatible reports. [score.py](score.py) submits one new evaluation and run per invocation. Install `azure-ai-projects` and `openai` in addition to the live dependencies. The original workflow used `azure-ai-projects==2.12.0`.

- **Text:** `python score.py text` submits the two recorded drafts in `samples/replay.json` as `query`, `response` and `version`. The two `string_check` criteria, `source_A` and `source_B`, check for literal labels `[A]` and `[B]`.
- **Audio:** Register a folder dataset containing only [conversation.wav](samples/conversation.wav) at its root. Register a second **file** dataset containing a one-line JSONL manifest like the one below, substituting the folder dataset's asset ID. Run `python score.py audio --manifest-id "<file-dataset-id>" --judge "<audio-judge-deployment>"` with the manifest dataset's ID and a compatible audio judge. This uses `builtin.task_completion_audio` version 1 and sets `evaluation_level` to `conversation` on the run.

```json
{"conversation_artifacts":{"audio":{"asset_id":"<folder-dataset-asset-id>","asset_file_path":"conversation.wav"}}}
```

Check the run and individual evaluator statuses in Foundry. Copy the printed ID pairs into `demo.local.json` after the runs complete. A completed check can still have a failing score. Review the actual wording and audio; a label count and one call are not evidence of production readiness.

## Edit, rebuild and rehearse

The ready-to-use deck is included. Editing source files alone does not change the presenter: it reads the HTML stored in the PowerPoint. To rebuild, close the deck and keep a separate copy of any manual edits. The builder replaces **only the generated deck in this project**.

| Source | Purpose |
| --- | --- |
| [present.py](present.py) | Local navigation, fixed browser actions, Azure authentication and REST calls. |
| [slides](slides) | Four standalone templates, nine browser exercises in `blocks.html`, four PowerPoint-only examples in `inserts.html`, and shared interactions and styles. |
| [samples](samples) | Synthetic recordings, normalized replay results, fictional policies and training examples. No Azure credentials are included. |
| [Demo Guide.html](Demo%20Guide.html) | Presenter instructions and the source of the PowerPoint speaker notes. The `cue` paragraphs become bold action prompts. |
| [build_deck.py](build_deck.py), [render.cjs](render.cjs) | Build a new widescreen deck from the authored sources, including 17 embedded content blocks, 17 snapshots and nine animated previews. No reference deck is needed. |
| [rehearse.cjs](rehearse.cjs) | Browser checks for navigation, audio, layouts, replay results and optional live actions. |

For authoring, use Python 3.10+, Node.js 20+ and Microsoft Edge. Run from this directory:

```console
python -m pip install python-pptx==1.0.2 Pillow lxml
npm install --no-save --package-lock=false playwright-core@1.58.2
python build_deck.py
```

Restart the presenter. In another terminal, run `node rehearse.cjs "<local presentation URL>"` using the full address printed by the launcher. This exercises replay only. Append `--live` **only** to make all 15 live requests with a fully configured account; some actions call several services and incur charges.

## Troubleshooting and cost

- **No live controls:** Confirm the file is named `demo.local.json` and restart. A missing or placeholder value produces an error on the exercise that needs it. For an unreadable or locked deck, close PowerPoint and relaunch.
- **401 or 403:** Check CLI sign-in, subscription, data-plane permissions and network access to the relevant resource. **404 or unsupported model:** Check the resource name, deployment name, API version and availability in your region. **429:** Wait and retry, or select Replay.
- **No sound or inactive PowerPoint buttons:** Use the browser, select Play call and include computer sound when sharing. Keep `samples/conversation.wav` beside the guide in its original subfolder.
- **Costs:** Live model and agent calls, Speech, Search, storage and new evaluations may incur charges. Quota is not reserved capacity. Managed Compute sizing is illustrative. No GPUs, training jobs, licensed weights, real-time voice agents, optimization jobs or recurring monitors are started by the presenter.
- **Cleanup:** Stopping Python stops only the local server. Review any resources, deployments and stored files you created in your own subscription. Do not remove shared resource groups. Product availability and preview labels reflect the demonstration, not a guarantee for another subscription.