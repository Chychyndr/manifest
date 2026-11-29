# Optional original upstream skills

The local manifest-* playbooks provide the lightweight default. Six complete upstream repositories are pinned as Git submodules for projects that need their original instructions and supporting files. The catalog in ../skills.lock records the exact public commit, skill path, license and Git blob SHA. Exact upstream license and notice files are also distributed under licenses/upstream/ (installed at .manifest/licenses/upstream/); their source blob hashes are recorded in skills.lock. The manifest MIT license applies only to local work. If copying original skill files, preserve all applicable upstream notices and attribution alongside them.

From a reviewed manifest checkout, initialize only the original you need, for example:

```sh
git submodule update --init vendor/impeccable
```

Read the upstream SKILL.md and relevant references from the pinned submodule. For installed projects, consult .manifest/skills.lock and the corresponding pinned public URL (https://github.com/OWNER/REPO/blob/COMMIT/PATH). Keep upstream checkouts separate from project code unless explicitly approved. Do not automatically execute external scripts, install hooks, or copy private content. If upstream instructions conflict with approved project rules, follow the project rules.

- [ub-mode](https://github.com/unclebob/ub-mode/blob/3da62bf3fcfd2034de41f30d920d2739e566171f/SKILL.md) — MIT
- [modern-web-guidance](https://github.com/GoogleChrome/modern-web-guidance/blob/4dd968349e54ca45a05dd5c818fb035c9054b022/skills/modern-web-guidance/SKILL.md) — Apache-2.0
- [caveman](https://github.com/JuliusBrussee/caveman/blob/b4ee71d557d96e3cbc14f88fa6e953a1362865f5/skills/caveman/SKILL.md) — Apache-2.0
- [humanizer](https://github.com/blader/humanizer/blob/b48c832f0f809c1b5658edbb838c2521b72f2413/SKILL.md) — MIT
- [ponytail](https://github.com/DietrichGebert/ponytail/blob/96608e078b2d5ea607c5c3b8b5a54d1c1fba6846/skills/ponytail/SKILL.md) — MIT
- [impeccable](https://github.com/pbakaus/impeccable/blob/d41d9860b0094dcb68030657da63461212835aaa/.agents/skills/impeccable/SKILL.md) — Apache-2.0

The other local playbooks remain independent instructions until their original source and redistribution terms are confirmed. Do not load two overlapping playbooks merely because both are available.

## Selective installation

From the pinned manifest source, run python scripts/manifest.py upstream impeccable --init, then install with --original impeccable (repeat for multiple names). The installer verifies the Gitlink, checkout and pinned SKILL.md blob and copies reviewed Git objects into .manifest/originals/ without enabling them automatically. Nested skills retain their tracked skill directory; root-level skills copy SKILL.md only. External repository-wide references remain available in the pinned source checkout. Use the original instead of the overlapping local playbook when its detail is needed. The source license and notices are under .manifest/licenses/upstream/. Scripts included by upstream are inert until explicitly reviewed and executed. Omitted selections persist on update; --no-originals removes managed originals. Ordinary installs never clone or initialize submodules. Explicit initialization uses shallow clones to limit traffic; if a server cannot fetch the pinned commit shallowly, initialize that reviewed submodule manually with git submodule update --init vendor/NAME and verify it before installation. The new update template initializes only previously selected originals; existing consumers must review and replace the active template once.
