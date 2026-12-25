"""CLI entry point for EchoAid Module 1 (Bilingual Audio Intake & Offline STT).

Examples:
    python 1_audio_stt_engine/cli.py --wav 1_audio_stt_engine/samples/sample_01_fire_chem_lab_en.wav --pretty
    python 1_audio_stt_engine/cli.py --batch-dir 1_audio_stt_engine/samples --show-telemetry
    python 1_audio_stt_engine/cli.py --mic --max-utterances 3 --out-dir outputs
    python 1_audio_stt_engine/cli.py --wav sample.wav --offline --language hi
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Ensure sibling package `audio_stt_engine` is importable when invoked directly
_MODULE_ROOT = Path(__file__).resolve().parent
if str(_MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MODULE_ROOT))

from audio_stt_engine import (  # noqa: E402
    AudioIntakeConfig,
    AudioIntakePipeline,
    LiveMicStream,
    generate_call_id,
)


def _print_state(state: str) -> None:
    print(f"[STATE] {state}", file=sys.stderr, flush=True)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="echoaid-mod1",
        description="EchoAid Module 1: Offline Silero VAD + faster-whisper -> CONTRACTS.md JSON",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--wav", type=Path, help="Path to a single .wav/.flac/.ogg file.")
    mode.add_argument("--batch-dir", type=Path, help="Process all .wav files in a directory.")
    mode.add_argument("--mic", action="store_true", help="Stream live microphone utterances.")

    parser.add_argument("--call-id", type=str, default=None, help="Explicit call_id override.")
    parser.add_argument("--model", type=str, default="base", help="Whisper model size (default: base).")
    parser.add_argument("--device", type=str, default="cpu", help="Inference device (default: cpu).")
    parser.add_argument("--compute-type", type=str, default="int8", help="Compute type (default: int8).")
    parser.add_argument("--cpu-threads", type=int, default=4, help="CPU threads for CTranslate2.")
    parser.add_argument("--beam-size", type=int, default=1, help="Beam size (1 = fastest CPU greedy).")
    parser.add_argument("--language", type=str, default=None, help="Force ISO-639-1 language (e.g. en, hi).")
    parser.add_argument("--offline", action="store_true", help="Require local cached model only (no network).")
    parser.add_argument("--no-vad", action="store_true", help="Bypass Silero VAD (diagnostic only).")
    parser.add_argument("--warmup", action="store_true", help="Warm up Whisper model before timing calls.")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    parser.add_argument("--show-telemetry", action="store_true", help="Print latency breakdown to stderr.")
    parser.add_argument("--out", type=Path, default=None, help="Write JSON payload to file (--wav mode).")
    parser.add_argument("--telemetry-out", type=Path, default=None, help="Save batch telemetry report JSON.")
    parser.add_argument("--out-dir", type=Path, default=None, help="Directory to save per-utterance JSON (--mic mode).")
    parser.add_argument("--max-utterances", type=int, default=None, help="Stop mic loop after N utterances.")
    return parser


def _dump_json(obj: object, pretty: bool) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2 if pretty else None)


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    config = AudioIntakeConfig.from_env(
        model_size=args.model,
        device=args.device,
        compute_type=args.compute_type,
        cpu_threads=max(1, args.cpu_threads),
        beam_size=max(1, args.beam_size),
        language=args.language.lower() if args.language else None,
        local_files_only=args.offline,
        disable_vad=args.no_vad,
    )
    state_cb = _print_state if args.show_telemetry or args.mic else None
    pipeline = AudioIntakePipeline(config=config, on_state_change=state_cb)

    if args.warmup:
        w_ms = pipeline.warmup()
        print(f"[WARMUP] Model '{config.model_size}' ({config.compute_type}) ready in {w_ms:.1f} ms", file=sys.stderr)

    if args.wav is not None:
        payload = pipeline.process_wav(args.wav, call_id=args.call_id, language=config.language)
        text = _dump_json(payload, args.pretty)
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text + "\n", encoding="utf-8")
        print(text)
        if args.show_telemetry:
            tel = pipeline.get_last_telemetry()
            print(f"[TELEMETRY] {json.dumps(tel)}", file=sys.stderr)
        return 0

    if args.batch_dir is not None:
        wavs = sorted(args.batch_dir.glob("*.wav"))
        if not wavs:
            print(f"No .wav files found in: {args.batch_dir}", file=sys.stderr)
            return 2
        if not args.warmup:
            w_ms = pipeline.warmup()
            print(f"[WARMUP] Model ready in {w_ms:.1f} ms", file=sys.stderr)
        results = []
        telemetry_rows = []
        for idx, wav_path in enumerate(wavs, start=1):
            cid = f"CALL-BATCH-{idx:03d}"
            payload = pipeline.process_wav(wav_path, call_id=cid, language=config.language)
            tel = pipeline.get_last_telemetry() or {}
            results.append(payload)
            telemetry_rows.append({"file": wav_path.name, **tel})
            print(
                f"{wav_path.name:36s} | lang={payload['detected_language']} "
                f"| total={payload['stage_latency_ms']:7.1f} ms "
                f"| vad={tel.get('vad_ms', 0):5.1f} ms "
                f"| asr={tel.get('asr_ms', 0):6.1f} ms "
                f"| <2s={'PASS' if tel.get('within_2s_budget') else 'FAIL'} "
                f"| text={payload['transcript'][:60]!r}",
                file=sys.stderr,
            )
        if args.telemetry_out is not None:
            args.telemetry_out.parent.mkdir(parents=True, exist_ok=True)
            args.telemetry_out.write_text(
                json.dumps(telemetry_rows, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        print(_dump_json(results, args.pretty))
        return 0

    # Live microphone streaming mode
    print("[MIC] Starting offline live capture. Press Ctrl+C to stop.", file=sys.stderr)
    if args.out_dir is not None:
        args.out_dir.mkdir(parents=True, exist_ok=True)
    with LiveMicStream(config=config, vad=pipeline.vad, on_state_change=state_cb) as mic:
        try:
            for utterance in mic.iter_utterances(max_utterances=args.max_utterances):
                cid = generate_call_id()
                payload = pipeline.process_audio_array(
                    utterance,
                    sample_rate=config.sample_rate,
                    call_id=cid,
                    language=config.language,
                )
                text = _dump_json(payload, args.pretty)
                print(text, flush=True)
                if args.out_dir is not None:
                    (args.out_dir / f"{cid}.json").write_text(text + "\n", encoding="utf-8")
                if args.show_telemetry:
                    print(f"[TELEMETRY] {json.dumps(pipeline.get_last_telemetry())}", file=sys.stderr)
        except KeyboardInterrupt:
            print("\n[MIC] Stopped by user.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
