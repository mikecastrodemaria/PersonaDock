"""Inference options shared by the chat and the panel runner.

Both paths must send the same options to Ollama so a panel reply is
comparable to a reply obtained in the regular chat.
"""

from typing import Dict, Optional, Tuple

from config import (
    DEFAULT_NUM_PREDICT,
    DEFAULT_REPEAT_PENALTY,
    DEFAULT_REPEAT_LAST_N,
    DEFAULT_STOP_TOKENS,
    REPETITION_WINDOW,
    REPETITION_THRESHOLD,
)
from conversation.context_builder import compute_num_ctx
from conversation.memory_manager import get_inference_only_options

TRACE_KEYS = ("temperature", "top_p", "num_predict", "num_ctx", "repeat_penalty", "seed")


def build_chat_options(
    conv_options: Optional[Dict],
    model_name: str,
    max_context_tokens: int,
    user_name: Optional[str] = None,
    seed: Optional[int] = None,
) -> Tuple[Dict, Dict]:
    """Complete a conversation's options with the app defaults.

    Returns:
        ``(chat_options, trace)`` — options for Ollama, and the subset stored
        with each reply so a result can be reproduced later.
    """
    opts = get_inference_only_options(conv_options)
    opts.setdefault("num_predict", DEFAULT_NUM_PREDICT)
    opts.setdefault("repeat_penalty", DEFAULT_REPEAT_PENALTY)
    opts.setdefault("repeat_last_n", DEFAULT_REPEAT_LAST_N)
    if "num_ctx" not in opts:
        opts["num_ctx"] = compute_num_ctx(max_context_tokens, opts["num_predict"])
    if "seed" not in opts and seed:
        opts["seed"] = int(seed)

    trace = {"model": model_name, **{k: opts[k] for k in TRACE_KEYS if k in opts}}

    if "stop" not in opts:
        stop_tokens = list(DEFAULT_STOP_TOKENS)
        if user_name:
            user_stop = f"\n{user_name}:"
            if user_stop not in stop_tokens:
                stop_tokens.append(user_stop)
        opts["stop"] = stop_tokens
    return opts, trace


def detect_repetition(text: str) -> bool:
    """True when the tail of ``text`` keeps repeating (runaway generation)."""
    if len(text) < REPETITION_WINDOW * 2:
        return False
    window = text[-REPETITION_WINDOW:]
    search_zone = text[-(REPETITION_WINDOW * (REPETITION_THRESHOLD + 1)):]
    return search_zone.count(window) >= REPETITION_THRESHOLD
