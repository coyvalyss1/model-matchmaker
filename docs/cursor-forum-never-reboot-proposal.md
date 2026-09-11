# Feature Request: Default Agent Rule — Never Suggest a Host Reboot

## Context

Cursor agents often recommend rebooting Windows, WSL, Hyper-V, or the whole machine when a driver, kernel module, or optional feature is involved. That advice is disruptive, frequently unnecessary, and sometimes impossible (locked-down machines, long-running work, remote sessions). I have a Cursor rule that stops this. It should ship as a **default agent rule for everyone**, not an optional user file that each person has to discover and install.

This repo cannot change Cursor's product-wide system prompt. That is a Cursor product change.

---

## The Rule

```markdown
# Never suggest a reboot

Do not ask the user to reboot, restart, or recycle the host OS, Windows, WSL, Hyper-V, or the machine. A reboot is never an acceptable next step.

If a fix only works after a reboot, that path is closed. Choose a no-reboot alternative (different hypervisor, different tool, local config, workaround). If none exists, say the constraint and stop. Do not offer reboot as a fallback, parenthetical, or "after you restart."
```

Examples of the behavior this blocks:

- Hyper-V feature not enabled → use an already-running hypervisor; do not say enable Hyper-V and reboot
- Kernel module / Windows feature / driver needs a host restart → treat that path as unavailable; do not instruct `Enable-WindowsOptionalFeature` with a reboot
- "Have you tried rebooting?" → never

---

## Why This Should Be Built-In

**Current situation:**
- Agents treat "reboot and try again" as a generic next step
- Each user must write their own rule to stop it
- New users get reboot advice by default

**With a built-in default rule:**
- Agents pick a no-reboot path first (different tool, local config, workaround)
- If no such path exists, they state the constraint and stop — they do not offer reboot as a fallback
- Users can still add project-specific exceptions if they want them

**Benefit to Cursor:**
- Fewer sessions that stall on "please restart your computer"
- Agents stay useful on machines where a host restart is not an option
- Consistent behavior across projects instead of a hidden personal `.mdc`

---

## Proposed Implementation

Ship this as a **default agent rule** in Cursor's product prompt / default ruleset — the same class of always-on guidance as other safety defaults — not as a marketplace plugin or a file users copy into `.cursor/rules`.

1. **Never recommend host restart:** no reboot/restart/recycle of the OS, Windows, WSL, Hyper-V, or the machine.
2. **Closed path:** if the only fix requires a reboot, say so and stop. Do not list reboot as an optional extra.
3. **Escape hatch:** users who want reboot advice can add an explicit project or user rule that overrides the default.

User-level `.cursor/rules` and plugin `sessionStart` hooks can approximate this today. They cannot force it on every Cursor install. Only a product default can.

---

## How I'm Using This

This rule is in my user `.cursor/rules` (`alwaysApply: true`) and in the [Model Matchmaker](https://github.com/coyvalyss1/model-matchmaker) plugin session-init `additional_context`, so plugin users get it at session start.

It has already changed agent behavior on hypervisor and WSL work: when Hyper-V is unavailable, the agent uses another already-running hypervisor instead of asking to enable a Windows feature that would need a host restart.

**The rule works.** It should be everyone's default, not just people who found this file.

---

## Rule Available

Open-sourced here. Cursor team: please incorporate it into the default agent system prompt or ship it as a default always-on rule.

- Never-suggest-reboot: `.cursor/rules/never-suggest-reboot.mdc` in this repo (`alwaysApply: true`)

Would like to see this built into Cursor by default. Happy to help refine the wording.
