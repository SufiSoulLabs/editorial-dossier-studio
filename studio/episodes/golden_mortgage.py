"""Step 1 — Standalone Story Producer for Episode #1 (ep_01_mortgage_frontload).

Reads zero downstream modules; writes self-contained episodes/ep_01_mortgage_frontload/1_story.json.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from studio.config import PROJECT_ROOT
from studio.contracts import (
    BeatPolarity,
    CarouselSlideOutline,
    EmotionRegister,
    LoopBridge,
    ProvenanceBlock,
    SourceCitation,
    StoryArchetype,
    StoryBeat,
    StoryScriptV1,
)
from studio.kernel.finmath import KERNEL_VERSION, compute_mortgage_frontload

GOLDEN_EPISODE_ID = "ep_01_mortgage_frontload"


def build_golden_mortgage_script() -> StoryScriptV1:
    """Construct the Decimal-verified StoryScriptV1 with embedded beat acting cues."""
    proof = compute_mortgage_frontload(
        principal=Decimal("400000"),
        annual_rate_pct=Decimal("6.42"),
        term_years=30,
        extra_monthly=Decimal("100"),
    )
    facts = proof.to_verified_facts()

    beats = (
        StoryBeat(
            "b01_hook", 1, "PREMISE_VIOLATION", EmotionRegister.URGENT_CONSPIRATORIAL,
            BeatPolarity.SHOCK, 0.92, 0.25,
            "On a 6.4% mortgage, 85% of payment one vanishes.",
            "On a six point four percent mortgage, eighty five percent of your first check vanishes.",
            ("annual_rate_pct", "month1_interest_share"), "MOD_THERMAL_RECEIPT_BURN", 0,
            acting={
                "qwen_instruct": (
                    "Sharp, authoritative American financial documentary narrator. Urgent, slightly "
                    "conspiratorial opening hook, crisp diction, brisk confident pace, downward gravity on vanishes."
                ),
                "chatterbox_exaggeration": 0.58, "chatterbox_cfg_weight": 0.38, "pause_after_ms": 140,
            },
        ),
        StoryBeat(
            "b02_baseline", 1, "US_MEDIAN_ANCHOR", EmotionRegister.ANALYTICAL_PROOF,
            BeatPolarity.CLARITY, 0.65, 0.50,
            "Here is a $400,000 home loan at today's rate. Month one, you wire $2,507.",
            "Here is a four hundred thousand dollar home loan at today's rate. "
            "Month one, you wire two thousand five hundred seven dollars.",
            ("loan_principal", "monthly_pi"), "MOD_THERMAL_RECEIPT_BURN", 0,
            acting={
                "qwen_instruct": (
                    "Measured, calm American investigative documentary tone like Vox or Bloomberg. "
                    "Crystal-clear articulation of dollar numbers, steady grounded rhythm."
                ),
                "chatterbox_exaggeration": 0.40, "chatterbox_cfg_weight": 0.46, "pause_after_ms": 130,
            },
        ),
        StoryBeat(
            "b03_month1_split", 1, "FIRST_TURN_CONTRAST", EmotionRegister.ANALYTICAL_PROOF,
            BeatPolarity.SHOCK, 0.78, 0.55,
            "$2,140 goes straight to interest. You keep $367.",
            "Two thousand one hundred forty dollars goes straight to interest. "
            "You keep three hundred sixty seven.",
            ("month1_interest", "month1_principal"), "MOD_THERMAL_RECEIPT_BURN", 0,
            acting={
                "qwen_instruct": (
                    "Crisp analytical contrast, deliberate slight pause before 'You keep', "
                    "understated dry emphasis on three hundred sixty seven."
                ),
                "chatterbox_exaggeration": 0.48, "chatterbox_cfg_weight": 0.42, "pause_after_ms": 180,
            },
        ),
        StoryBeat(
            "b04_year1_audit", 2, "ESCALATION_YEAR_ONE", EmotionRegister.QUIET_DISBELIEF,
            BeatPolarity.CLARITY, 0.72, 0.65,
            "Stretch that across your first year. $30,087 leaves your checking account. "
            "$25,548 goes to the bank. Only $4,539 buys your house.",
            "Stretch that across your entire first year. Thirty thousand eighty seven dollars "
            "leaves your checking account. Twenty five thousand five hundred forty eight goes "
            "to the bank. Only four thousand five hundred thirty nine buys your house.",
            ("year1_total_paid", "year1_interest", "year1_equity"), "MOD_LEDGER_REVEAL", 0,
            acting={
                "qwen_instruct": (
                    "Building factual momentum with quiet disbelief on 'Only four thousand five hundred "
                    "thirty nine buys your house'. Clean American broadcast voice."
                ),
                "chatterbox_exaggeration": 0.50, "chatterbox_cfg_weight": 0.40, "pause_after_ms": 190,
            },
        ),
        StoryBeat(
            "b05_crossover_question", 2, "PRE_TWIST_SETUP", EmotionRegister.URGENT_CONSPIRATORIAL,
            BeatPolarity.TWIST_DREAD, 0.80, 0.30,
            "So when does your equity finally beat the bank?",
            "So when does your equity finally beat the bank?",
            (), "MOD_AMORTIZATION_CROSSOVER", 0,
            acting={
                "qwen_instruct": (
                    "Inquisitive, slightly rising documentary inflection pulling the listener into a reveal."
                ),
                "chatterbox_exaggeration": 0.55, "chatterbox_cfg_weight": 0.38, "pause_after_ms": 240,
            },
        ),
        StoryBeat(
            "b06_crossover_twist", 2, "MAJOR_MATH_TWIST", EmotionRegister.QUIET_DISBELIEF,
            BeatPolarity.TWIST_DREAD, 0.95, 0.55,
            "Not year five. Not year ten. Year 19.3. "
            "By year thirty, you've paid $502,615 in interest alone—more than the house cost.",
            "Not year five. Not year ten. Year nineteen point three. "
            "By year thirty, you've paid five hundred two thousand six hundred fifteen dollars "
            "in interest alone, more than the house cost.",
            ("crossover_year", "total_interest_30yr"), "MOD_AMORTIZATION_CROSSOVER", 240,
            acting={
                "qwen_instruct": (
                    "Staccato measured beats on 'Not year five. Not year ten.' then sober broadcast gravity "
                    "on 'Year nineteen point three' and 'more than the house cost'."
                ),
                "chatterbox_exaggeration": 0.60, "chatterbox_cfg_weight": 0.36, "pause_after_ms": 210,
            },
        ),
        StoryBeat(
            "b07_lever_and_loop", 3, "ACTIONABLE_MECHANIC_AND_SEAMLESS_LOOP",
            EmotionRegister.EMPOWERING_PAYOFF, BeatPolarity.MASTERY_RELIEF, 0.88, 0.45,
            "Here's the mechanic banks never highlight. Add $100 a month to principal from month one—"
            "you shave 3.1 years and delete $62,560 of interest—and that front-loaded curve is the exact reason",
            "Here is the mechanic banks never highlight. Add one hundred dollars a month to principal "
            "from month one, you shave three point one years and delete sixty two thousand five hundred "
            "sixty dollars of interest, and that front-loaded curve is the exact reason",
            ("extra_monthly", "extra_years_shaved", "extra_interest_saved"), "MOD_PRINCIPAL_LEVER_SPLIT", 0,
            acting={
                "qwen_instruct": (
                    "Confident, empowering American narrator pivot. Crisp punch on 'sixty two thousand five "
                    "hundred sixty dollars', ending 'is the exact reason' on a smooth open cadence for looping."
                ),
                "chatterbox_exaggeration": 0.52, "chatterbox_cfg_weight": 0.40, "pause_after_ms": 0,
            },
        ),
    )

    carousel = (
        CarouselSlideOutline(1, "THUMB_STOP_HOOK", "Why a 6.42% Mortgage Eats 85.4% of Payment #1"),
        CarouselSlideOutline(2, "MONTH_1_RECEIPT", "Month 1 on $400K: $2,140 Bank vs $367 Equity"),
        CarouselSlideOutline(3, "YEAR_1_LEDGER", "Year 1 Audit: $25,548 Interest vs $4,539 Equity"),
        CarouselSlideOutline(4, "CROSSOVER_TWIST", "Your Equity Doesn't Beat the Bank Until Year 19.3"),
        CarouselSlideOutline(5, "TOTAL_INTEREST_SHOCK", "30-Year Interest ($502,615) Exceeds the $400K House"),
        CarouselSlideOutline(
            6, "SAVE_CHEATSHEET", "The +$100 Principal Lever: Save $62,560 & Shave 3.1 Years",
            cta="Save this amortization audit or share it with someone house hunting.",
        ),
    )

    return StoryScriptV1(
        schema_version="story_script.v1",
        episode_id=GOLDEN_EPISODE_ID,
        archetype=StoryArchetype.THE_HIDDEN_LEAK,
        target_duration_s=42,
        provenance=ProvenanceBlock(
            kernel_version=KERNEL_VERSION,
            sources=(SourceCitation("FRED", "MORTGAGE30US", 6.42, "2026-11-21"),),
            verified_facts=facts,
            math_hash=proof.math_hash(),
        ),
        beats=beats,
        loop_bridge=LoopBridge(
            closing_clause="...and that front-loaded curve is the exact reason",
            connects_to_opening_words="On a six point four percent mortgage, eighty five percent of your first check vanishes.",
        ),
        dm_send_trigger="caption_and_quiet_seal:homebuyers_house_hunting",
        comment_trigger="extra_100_monthly_principal_vs_sp500_at_6_42_pct",
        carousel_outline=carousel,
    )


def export_golden_mortgage_script(root: Path = PROJECT_ROOT) -> Path:
    """Write standalone Step 1 artifact -> episodes/ep_01_mortgage_frontload/1_story.json."""
    story = build_golden_mortgage_script()
    out_path = root / "episodes" / GOLDEN_EPISODE_ID / "1_story.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(story.to_json() + "\n", encoding="utf-8")
    return out_path


if __name__ == "__main__":
    print(f"Step 1 wrote -> {export_golden_mortgage_script()}")
