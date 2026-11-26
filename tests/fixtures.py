"""Shared deterministic JSON fixtures for isolated module testing (<=300 lines)."""

from __future__ import annotations

from studio.contracts import (
    AudioTimelineV1,
    BeatPolarity,
    BroadcastMetrics,
    CameraSpec,
    CanvasSpec,
    CaptionChunk,
    CarouselSlideOutline,
    CarouselSpec,
    CoverSpec,
    CueEvent,
    DirectorCueSheetV1,
    EmotionRegister,
    FoleyEvent,
    LoopBridge,
    LoopSeamSpec,
    MicroBeat,
    MusicActEnvelope,
    PacingMetrics,
    ProvenanceBlock,
    SceneGraphV1,
    SilencePocket,
    SourceCitation,
    StageSpec,
    StageTransition,
    StoryArchetype,
    StoryBeat,
    StoryScriptV1,
    ThreeLaneLayout,
    TransitionType,
    VoiceEngine,
    WordToken,
    WorldMode,
    compute_visual_frame,
)


def sample_story() -> StoryScriptV1:
    return StoryScriptV1(
        schema_version="story_script.v1",
        episode_id="2026-11-27_mortgage-frontload",
        archetype=StoryArchetype.THE_HIDDEN_LEAK,
        target_duration_s=42,
        provenance=ProvenanceBlock(
            kernel_version="finmath-2.0.0",
            sources=(SourceCitation("FRED", "MORTGAGE30US", 6.42, "2026-11-21"),),
            verified_facts={
                "loan_principal": "$400,000", "monthly_pi": "$2,507",
                "month1_interest_share": "85.4%", "extra_100_saved": "$62,560",
            },
            math_hash="sha256:9f84c12a34b567890123456789abcdef",
        ),
        beats=(
            StoryBeat(
                "b01_hook", 1, "PREMISE_VIOLATION", EmotionRegister.URGENT_CONSPIRATORIAL,
                BeatPolarity.SHOCK, 0.92, 0.25,
                "On a 6.4% mortgage, 85% of payment one vanishes.",
                "On a six point four percent mortgage, eighty five percent of payment one vanishes.",
                ("month1_interest_share",), "MOD_THERMAL_RECEIPT_BURN", 0,
            ),
        ),
        loop_bridge=LoopBridge(
            "...and that front-loaded curve is the exact reason",
            "On a 6.4% mortgage...",
        ),
        dm_send_trigger="caption_and_quiet_seal:homebuyers_house_hunting",
        comment_trigger="extra_100_principal_vs_sp500_at_6_42_pct",
        carousel_outline=tuple(
            CarouselSlideOutline(i, f"ROLE_{i}", f"Slide {i} headline") for i in range(1, 7)
        ),
    )


def sample_audio() -> AudioTimelineV1:
    return AudioTimelineV1(
        schema_version="audio_timeline.v1",
        episode_id="2026-11-27_mortgage-frontload",
        voice_engine=VoiceEngine.QWEN3_TTS_1_7B_CUSTOMVOICE,
        voice_speaker_id="Ryan",
        sample_rate_hz=48000,
        duration_ms=42167,
        aligner_used="mms_fa_ctc_v1",
        master_wav_uri="r2://dm-media/2026-11-27_mortgage-frontload/master.wav",
        broadcast_metrics=BroadcastMetrics(-14.08, -1.12, 5.4, 0.008, 0.0, 0.93),
        words=(
            WordToken("w_001", "b01_hook", "On", "on", 40, 150, 65),
            WordToken("w_007", "b01_hook", "85%", "eighty five percent", 1420, 2110, 1455, True, True),
        ),
        silence_pockets=(SilencePocket(28410, 28660, "PRE_TWIST_DROP"),),
        foley_events=(FoleyEvent("f_01", "w_007", "cc0_stamp_heavy_04", 1440, 0.0, -6.5, -0.4),),
        music_envelope=(MusicActEnvelope(1, 0, 13100, "acestep_noir_pulse_108bpm_A", -16.0, -14.0),),
    )


def _micro_beats(prefix: str, start_frame: int, count: int) -> tuple[MicroBeat, ...]:
    return tuple(
        MicroBeat(
            f"{prefix}_mb{i:02d}", start_frame + i * 50, "w_007",
            "COUNTER_LOCK" if i % 2 == 0 else "HIGHLIGHT_SWIPE",
            f"step_{i}", -33, 0.0, float(i + 1), 12, "expo_out",
        )
        for i in range(count)
    )


def sample_scene_graph() -> SceneGraphV1:
    return SceneGraphV1(
        schema_version="scene_graph.v1",
        canvas=CanvasSpec(1080, 1920, 30, "bt709"),
        world_mode=WorldMode.ARCHIVAL_LIGHT,
        palette={"bg": "#F3F0E9", "ink": "#0E1B30", "loss": "#BE2617", "gain": "#0D7A6F"},
        lanes=ThreeLaneLayout(),
        stages=(
            StageSpec(
                "st01_receipt_hook", 0, 270, "MOD_THERMAL_RECEIPT_BURN", "MONTH 1 MORTGAGE RECEIPT",
                CameraSpec(1.0, 1.06, "cubic_out"), StageTransition(TransitionType.MATCH_CUT_SCALE, 6),
                {"total": "$2,507"}, _micro_beats("st01", 10, 4),
            ),
            StageSpec(
                "st02_year1_ledger", 270, 600, "MOD_LEDGER_REVEAL", "YEAR 1: $25,548 TO THE BANK",
                CameraSpec(1.0, 1.04, "linear"), StageTransition(TransitionType.WHIP_PAN_CONTRAST, 6),
                {"year1_interest": "$25,548"}, _micro_beats("st02", 280, 5),
            ),
            StageSpec(
                "st03_crossover_curve", 600, 960, "MOD_AMORTIZATION_CROSSOVER", "CROSSOVER TAKES 19.3 YEARS",
                CameraSpec(1.0, 1.05, "cubic_out"), StageTransition(TransitionType.HARD_CUT_PLOSIVE, 0),
                {"crossover_month": 232}, _micro_beats("st03", 610, 5),
            ),
            StageSpec(
                "st04_extra_100_lever", 960, 1260, "MOD_PRINCIPAL_LEVER_SPLIT", "ONE EXTRA $100 SAVES $62,560",
                CameraSpec(1.0, 1.03, "cubic_out"), StageTransition(TransitionType.LOOP_MORPH_RETURN, 6),
                {"saved": "$62,560"}, _micro_beats("st04", 970, 4),
            ),
        ),
        captions=(CaptionChunk("c01", 1, 42, 1300, ("On a", "6.4%", "mortgage,"), (1,)),),
        cover_spec=CoverSpec("85% GONE", "Month 1 Mortgage Math", "#BE2617"),
        carousel_spec=CarouselSpec("1080x1350", 6, "EDITORIAL_TEARSHEET"),
    )


def sample_director() -> DirectorCueSheetV1:
    return DirectorCueSheetV1(
        schema_version="director_cue_sheet.v1",
        episode_id="2026-11-27_mortgage-frontload",
        fps=30,
        total_frames=1260,
        master_clock_source="audio_timeline.v1",
        pacing_metrics=PacingMetrics(4, 18, 2.33, 0.41, 1450),
        entropy_fingerprint=(
            "THE_HIDDEN_LEAK", "ARCHIVAL_LIGHT", "MOD_THERMAL_RECEIPT_BURN",
            "NOIR_PULSE", "BURST_HOLD_PUNCH", "CRIMSON_ACCENT",
        ),
        max_similarity_last_7=0.17,
        cue_events=(
            CueEvent(
                compute_visual_frame(1455, -33, 30), 1422, "w_007",
                "foley:f_01@1440ms", "resume_after_220ms_drop",
                "st01_receipt_hook.highlight_pct -> 85.4", "micro_punch_scale(1.03, 4f)", -33,
            ),
        ),
        loop_seam=LoopSeamSpec(6, 40, "st01_receipt_hook.header"),
    )
