"""Pretty-printer: AST -> canonical DSL text.

Produces compact form (FR5, not FR 5) with preserved time units.
"""

from __future__ import annotations

from .ast import (
    AnnotatedSchedule,
    Annotation,
    Atomic,
    AversiveSchedule,
    Binding,
    Compound,
    CompoundParam,
    ExtensionCall,
    IdentifierRef,
    Import,
    LimitedHold,
    Modifier,
    ParamDecl,
    Program,
    ScheduleExpr,
    SecondOrder,
    Special,
)
from .errors import ParseError
from .experiment import (
    Criterion,
    ExperimenterJudgment,
    FixedSessions,
    Paper,
    Phase,
    PhaseRef,
    PhaseSequence,
    Stability,
)
from .lexer import tokenize
from .respondent import (
    CSExpr,
    CSOnly,
    Compound as RespondentCompound,
    Contingency,
    Differential,
    Duration,
    ExplicitlyUnpaired,
    Extinction,
    ITI,
    PairBackward,
    PairForwardDelay,
    PairForwardTrace,
    PairSimultaneous,
    Serial,
    TrulyRandom,
    USOnly,
)
from .tokens import TokenType


def format_program(program: Program | PhaseSequence | Paper) -> str:
    """Format a parsed Program, PhaseSequence, or Paper to DSL text.

    ``parse(format_program(p))`` yields the same tree as ``p``. A
    PhaseSequence is written as ``phase`` blocks (a phase built from a
    ``shaping`` block is written back as that block); expanded
    ``progressive`` steps are written as one ``phase`` each.
    """
    if isinstance(program, PhaseSequence):
        text = _fmt_phase_sequence(program)
    elif isinstance(program, Paper):
        text = _fmt_paper(program)
    else:
        text = _fmt_single_program(program)
    if not program.imports:
        return text
    return "\n".join(_fmt_import(i) for i in program.imports) + "\n\n" + text


def _fmt_import(imp: Import) -> str:
    return f"import {imp.name}" + (f' from "{imp.source}"' if imp.source else "")


def _fmt_extension_value(value) -> str:
    if isinstance(value, (bool, int, float, str, dict, list)):
        return _fmt_ann_value(value)
    return format_expr(value)


def _fmt_single_program(program: Program) -> str:
    parts: list[str] = []

    for ann in program.program_annotations:
        parts.append(_fmt_annotation(ann))

    for decl in program.param_decls:
        parts.append(f"{decl.name} = {_fmt_value(decl.value, decl.time_unit)}")

    for binding in program.bindings:
        parts.append(f"let {binding.name} = {format_expr(binding.value)}")

    parts.append(format_expr(program.schedule))
    return "\n".join(parts)


# --- Experiment layer ---

_INDENT = "  "


def _indent(text: str, level: int = 1) -> str:
    pad = _INDENT * level
    return "\n".join(pad + line if line else line for line in text.split("\n"))


def _fmt_paper(paper: Paper) -> str:
    head = [_fmt_annotation(a) for a in paper.shared_annotations]
    blocks: list[str] = []
    for exp in paper.experiments:
        if isinstance(exp.body, PhaseSequence):
            body = _fmt_phase_sequence(exp.body)
        else:
            body = _fmt_single_program(exp.body)
        blocks.append(f"experiment {exp.label}:\n{_indent(body)}")
    if head:
        return "\n".join(head) + "\n\n" + "\n\n".join(blocks)
    return "\n\n".join(blocks)


def _fmt_phase_sequence(seq: PhaseSequence) -> str:
    head = [_fmt_annotation(a) for a in seq.shared_annotations]
    blocks: list[str] = []
    phases = list(seq.phases)
    i = 0
    while i < len(phases):
        n = _staged_run_length(phases, i)
        if n:
            blocks.append(_fmt_staged_shaping(phases[i : i + n]))
            i += n
        else:
            blocks.append(_fmt_phase(phases[i]))
            i += 1
    if head:
        return "\n".join(head) + "\n\n" + "\n\n".join(blocks)
    return "\n\n".join(blocks)


def _shaping_annotation(phase: Phase) -> Annotation | None:
    """The `@procedure("shape", ...)` a `shaping` block attaches, if any."""
    if not phase.phase_annotations:
        return None
    first = phase.phase_annotations[0]
    if (
        first.keyword == "procedure"
        and first.positional == "shape"
        and isinstance(first.params, dict)
        and first.params.get("method") in ("artful", "percentile")
    ):
        return first
    return None


def _fmt_phase(phase: Phase) -> str:
    shape = _shaping_annotation(phase)
    if shape is not None:
        if shape.params["method"] == "artful" and phase.schedule == Special(kind="CRF"):
            return _fmt_shaping(phase, shape)
        if shape.params["method"] == "percentile" and isinstance(phase.schedule, Modifier):
            return _fmt_shaping(phase, shape)

    lines = [_fmt_annotation(a) for a in phase.phase_annotations]
    lines.extend(_fmt_criterion(phase.criterion, phase.label))
    match phase.schedule:
        case None:
            lines.append("no_schedule")
        case PhaseRef(ref=ref):
            lines.append(f"use {ref}")
        case expr:
            lines.append(format_expr(expr))
    return f"phase {phase.label}:\n" + _indent("\n".join(lines))


def _fmt_shaping(phase: Phase, shape: Annotation) -> str:
    """Write a phase built from a `shaping` block back as that block."""
    params = shape.params
    lines = [f"target = {_fmt_ann_value(params['target'])}", f"method = {params['method']}"]
    if "approximations" in params:
        lines.append(f"approximations = {_fmt_ann_value(list(params['approximations']))}")
    criterion = phase.criterion
    if params["method"] == "artful":
        if "dimension" in params:
            lines.append(f"dimension = {params['dimension']}")
        if isinstance(criterion, ExperimenterJudgment):
            criterion = None  # the block's default criterion
    else:
        mod = phase.schedule
        assert isinstance(mod, Modifier)
        lines.append(f"dimension = {mod.pctl_target}")
        lines.append(f"percentile_rank = {mod.pctl_rank}")
        if mod.pctl_window is not None:
            lines.append(f"percentile_window = {mod.pctl_window}")
        if mod.pctl_dir is not None and mod.pctl_dir != "below":
            lines.append(f"percentile_dir = {mod.pctl_dir}")
    lines.extend(_fmt_annotation(a) for a in phase.phase_annotations[1:])
    lines.extend(_fmt_criterion(criterion, phase.label))
    return f"shaping {phase.label}:\n" + _indent("\n".join(lines))


def _staged_run_length(phases: list[Phase], start: int) -> int:
    """Length of the `shaping ... method = staged` expansion beginning at
    ``start`` (phases ``<L>_1 .. <L>_n``, n >= 2, sharing the same
    `@procedure("shape", method="staged")`, annotations, and criterion), or 0.
    """
    first = phases[start]
    anns = first.phase_annotations
    if not anns:
        return 0
    proc = anns[0]
    if not (
        proc.keyword == "procedure"
        and proc.positional == "shape"
        and isinstance(proc.params, dict)
        and proc.params.get("method") == "staged"
        and first.label.endswith("_1")
    ):
        return 0
    base = first.label[: -len("_1")]
    n = 0
    for k, phase in enumerate(phases[start:], start=1):
        if (
            phase.label != f"{base}_{k}"
            or phase.phase_annotations != anns
            or phase.criterion != first.criterion
            or phase.schedule is None
            or isinstance(phase.schedule, PhaseRef)
        ):
            break
        n = k
    return n if n >= 2 else 0


def _fmt_staged_shaping(phases: list[Phase]) -> str:
    first = phases[0]
    params = first.phase_annotations[0].params
    lines = [f"target = {_fmt_ann_value(params['target'])}", "method = staged"]
    if "approximations" in params:
        lines.append(f"approximations = {_fmt_ann_value(list(params['approximations']))}")
    stages = ", ".join(format_expr(p.schedule) for p in phases)  # type: ignore[arg-type]
    lines.append(f"stages = [{stages}]")
    lines.extend(_fmt_annotation(a) for a in first.phase_annotations[1:])
    lines.extend(_fmt_criterion(first.criterion, first.label))
    label = first.label[: -len("_1")]
    return f"shaping {label}:\n" + _indent("\n".join(lines))


def _fmt_criterion(criterion: Criterion | None, label: str) -> list[str]:
    match criterion:
        case None:
            return []
        case FixedSessions(count=n):
            return [f"sessions = {n}"]
        case Stability(measure=None) as st:
            out: list[str] = []
            if st.min_sessions is not None:
                out.append(f"sessions >= {st.min_sessions}")
            args = [st.method]
            if st.window_sessions is not None:
                args.append(f"window={st.window_sessions}")
            if st.max_change_pct is not None:
                args.append(f"threshold={_fmt_num(st.max_change_pct)}%")
            out.append(f"stable({', '.join(args)})")
            return out
    raise ValueError(
        f"phase '{label}': criterion {criterion!r} has no text form in a phase block"
    )


def format_expr(expr: ScheduleExpr) -> str:
    """Format a single schedule expression to DSL text."""
    match expr:
        case Atomic(schedule_type=st, value=val, time_unit=unit):
            return f"{st}{_fmt_value(val, unit)}"

        case Special(kind=kind):
            return kind

        case Compound(combinator=comb, components=components, params=params):
            parts = [format_expr(c) for c in components]
            if params:
                for k, p in params.items():
                    parts.append(f"{k}={_fmt_value(p.value, p.time_unit)}")
            return f"{comb.value}({', '.join(parts)})"

        case Modifier(modifier="PR", pr_step=step, pr_start=start, pr_increment=inc):
            if step and (start is not None or inc is not None):
                params = [step]
                if start is not None:
                    params.append(f"start={_fmt_num(start)}")
                if inc is not None:
                    params.append(f"increment={_fmt_num(inc)}")
                return f"PR({', '.join(params)})"
            # Always emit a parenthesised form so the printed text re-parses;
            # the bare `PR` keyword alone is reserved to error at parse time
            # (error_pr_bare fixture).
            return f"PR({step or 'hodos'})"

        case Modifier(modifier="Repeat", value=count, inner=inner) if inner is not None and count is not None:
            return f"Repeat({_fmt_num(count)}, {format_expr(inner)})"

        case Modifier(modifier=mod, value=val, time_unit=unit) if val is not None:
            return f"{mod}{_fmt_value(val, unit)}"

        case LimitedHold(hold_duration=dur, inner=inner, time_unit=unit):
            return f"{format_expr(inner)} LH{_fmt_value(dur, unit)}"

        case SecondOrder(overall=overall, unit=unit):
            return f"{format_expr(overall)}({format_expr(unit)})"

        case IdentifierRef(name=name):
            return name

        case ExtensionCall(module=module, name=name, args=args, params=params):
            shown = [_fmt_extension_value(a) for a in args]
            shown += [f"{k}={_fmt_extension_value(v)}" for k, v in params.items()]
            return f"{module}.{name}({', '.join(shown)})"

        case AversiveSchedule(kind=kind, params=params):
            args = []
            for k, v in params.items():
                if isinstance(v, dict):
                    args.append(f"{k}={_fmt_value(v['value'], v.get('time_unit'))}")
                else:
                    args.append(f"{k}={v}")
            return f"{kind}({', '.join(args)})"

        case AnnotatedSchedule(expr=inner, annotations=anns):
            parts = [format_expr(inner)]
            for ann in anns:
                parts.append(_fmt_annotation(ann))
            return " ".join(parts)

        case PairForwardDelay(cs=cs, us=us, isi=isi, cs_duration=csd):
            return (
                f"Pair.ForwardDelay({_fmt_stim(cs)}, {_fmt_stim(us)}, "
                f"isi={_fmt_duration(isi)}, cs_duration={_fmt_duration(csd)})"
            )

        case PairForwardTrace(cs=cs, us=us, trace_interval=ti, cs_duration=csd):
            inner = f"Pair.ForwardTrace({_fmt_stim(cs)}, {_fmt_stim(us)}, trace_interval={_fmt_duration(ti)}"
            if csd is not None:
                inner += f", cs_duration={_fmt_duration(csd)}"
            return inner + ")"

        case PairSimultaneous(cs=cs, us=us):
            return f"Pair.Simultaneous({_fmt_stim(cs)}, {_fmt_stim(us)})"

        case PairBackward(us=us, cs=cs, isi=isi):
            return f"Pair.Backward({_fmt_stim(us)}, {_fmt_stim(cs)}, isi={_fmt_duration(isi)})"

        case Extinction(cs=cs):
            return f"Extinction({_fmt_stim(cs)})"

        case CSOnly(cs=cs, trials=trials):
            return f"CSOnly({_fmt_stim(cs)}, trials={trials})"

        case USOnly(us=us, trials=trials):
            return f"USOnly({_fmt_stim(us)}, trials={trials})"

        case Contingency(p_us_given_cs=p1, p_us_given_no_cs=p2):
            return f"Contingency({_fmt_num(p1)}, {_fmt_num(p2)})"

        case TrulyRandom(cs=cs, us=us, p=p):
            if p is None:
                return f"TrulyRandom({_fmt_stim(cs)}, {_fmt_stim(us)})"
            return f"TrulyRandom({_fmt_stim(cs)}, {_fmt_stim(us)}, p={_fmt_num(p)})"

        case ExplicitlyUnpaired(cs=cs, us=us, min_separation=ms):
            if ms is None:
                return f"ExplicitlyUnpaired({_fmt_stim(cs)}, {_fmt_stim(us)})"
            return f"ExplicitlyUnpaired({_fmt_stim(cs)}, {_fmt_stim(us)}, min_separation={_fmt_duration(ms)})"

        case RespondentCompound(cs_list=cs_list, mode=mode):
            items = ", ".join(_fmt_stim(cs) for cs in cs_list)
            if mode == "Simultaneous":
                return f"Compound(cs_list=[{items}])"
            return f"Compound(cs_list=[{items}], mode={mode})"

        case Serial(cs_list=cs_list, isi=isi):
            items = ", ".join(_fmt_stim(cs) for cs in cs_list)
            return f"Serial(cs_list=[{items}], isi={_fmt_duration(isi)})"

        case ITI(distribution=dist, mean=mean):
            return f"ITI({dist}, mean={_fmt_duration(mean)})"

        case Differential(cs_positive=pos, cs_negative=neg, us=us):
            if us is None:
                return f"Differential(cs_positive={_fmt_stim(pos)}, cs_negative={_fmt_stim(neg)})"
            return (
                f"Differential(cs_positive={_fmt_stim(pos)}, "
                f"cs_negative={_fmt_stim(neg)}, us={_fmt_stim(us)})"
            )

        case _:
            return repr(expr)


def _fmt_stim(stim: CSExpr) -> str:
    """Format a stimulus: a Compound, or a label, quoted unless it is an identifier."""
    if not isinstance(stim, str):
        return format_expr(stim)
    try:
        tokens = [tok for tok in tokenize(stim) if tok.type != TokenType.EOF]
    except ParseError:
        tokens = []
    if len(tokens) == 1 and tokens[0].type == TokenType.IDENTIFIER and tokens[0].value == stim:
        return stim
    return f'"{stim}"'


def _fmt_duration(dur: Duration) -> str:
    return f"{_fmt_num(dur.value)}{dur.unit}"


def _fmt_annotation(ann: Annotation) -> str:
    """Format a single annotation."""
    source = ann.label or ann.keyword
    if ann.positional is None and not ann.params:
        return f"@{source}"
    parts: list[str] = []
    if ann.positional is not None:
        parts.append(_fmt_ann_value(ann.positional))
    if ann.params:
        for key, val in ann.params.items():
            parts.append(f"{key}={_fmt_ann_value(val)}")
    return f"@{source}({', '.join(parts)})"


def _fmt_ann_value(val) -> str:
    """Format an annotation argument value."""
    if val is None:
        return "none"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, str):
        return f'"{val}"'
    if isinstance(val, dict):
        if set(val) == {"value", "time_unit"} and isinstance(val["time_unit"], str):
            # time_value: {"value": 60, "time_unit": "min"}
            return f"{_fmt_num(val['value'])}{val['time_unit']}"
        # object literal: {key = value, ...}
        return "{" + ", ".join(f"{k}={_fmt_ann_value(v)}" for k, v in val.items()) + "}"
    if isinstance(val, list):
        return "[" + ", ".join(_fmt_ann_value(v) for v in val) + "]"
    return _fmt_num(val)


def _fmt_value(val: float, unit: str | None) -> str:
    """Format a numeric value with optional time unit."""
    return f"{_fmt_num(val)}{unit or ''}"


def _fmt_num(val: float) -> str:
    """Format a number, dropping .0 for integers."""
    if val == int(val):
        return str(int(val))
    return str(val)
