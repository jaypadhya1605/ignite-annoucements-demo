"""Optional: submit one new Foundry evaluation of the fixed synthetic samples."""

import argparse
import json
from pathlib import Path

from present import CALL, project_endpoint, setting


def text_inputs():
    replay = json.loads(Path(__file__).with_name("samples").joinpath("replay.json").read_bytes())
    fields = {name: {"type": "string"} for name in ("query", "response", "version")}
    source = {"type": "file_content", "content": [
        {"item": {"query": CALL, "response": draft["text"], "version": draft["version"]}}
        for draft in replay["improve"]
    ]}
    checks = [{"type": "string_check", "name": "source_" + letter, "input": "{{item.response}}",
               "reference": f"[{letter}]", "operation": "like"} for letter in ("A", "B")]
    return fields, source, checks


def audio_inputs(manifest_id, judge):
    fields = {"conversation_artifacts": {"type": "object", "properties": {"audio": {"type": "object"}},
                                         "required": ["audio"]}}
    source = {"type": "file_id", "id": manifest_id}
    checks = [{"type": "azure_ai_evaluator", "name": "task_completion_audio",
               "evaluator_name": "builtin.task_completion_audio", "evaluator_version": "1",
               "initialization_parameters": {"deployment_name": judge}}]
    return fields, source, checks


def submit(client, args):
    audio = args.kind == "audio"
    fields, source, checks = audio_inputs(args.manifest_id, args.judge) if audio else text_inputs()
    name = "Synthetic call completion" if audio else "ID card policy citations"
    evaluation = client.evals.create(
        name=name,
        data_source_config={"type": "custom", "include_sample_schema": False,
                            "item_schema": {"type": "object", "properties": fields, "required": list(fields)}},
        testing_criteria=checks,
    )
    run = client.evals.runs.create(
        eval_id=evaluation.id, name=name, data_source={"type": "jsonl", "source": source},
        extra_body={"evaluation_level": "conversation"} if audio else None,
    )
    return {args.kind + "_eval": evaluation.id, args.kind + "_run": run.id}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="kind", required=True)
    commands.add_parser("text", help="Check the two recorded drafts for source labels.")
    audio = commands.add_parser("audio", help="Evaluate the two-voice synthetic conversation.")
    audio.add_argument("--manifest-id", required=True, help="Foundry file dataset ID for the JSONL manifest.")
    audio.add_argument("--judge", required=True, help="Deployment name of an audio-capable judge.")
    args = parser.parse_args()

    from azure.ai.projects import AIProjectClient
    from azure.identity import AzureCliCredential

    credential = AzureCliCredential(subscription=setting("subscription"))
    with AIProjectClient(endpoint=project_endpoint(), credential=credential) as project:
        with project.get_openai_client() as client:
            ids = submit(client, args)
    print("Submitted. Check completion and individual results in Foundry before using these IDs locally:")
    print(json.dumps(ids, indent=2))


if __name__ == "__main__":
    main()
