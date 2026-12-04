"""plan_order: a Terraform plan never deletes a resource that a resource it updates still depends on.

Terraform's default order destroys a dependency before updating its dependent (hashicorp/terraform docs/destroying.md:
"the remaining dependency of `A update` on `B destroy`"). When the provider refuses to delete something still in use,
the apply stops half way. Google does: Boldwright/boldwright-websites main run 42055375986 planned "1 to change, 3 to
destroy" and failed with "backend_service ... is already being used by ... urlMaps/customer-websites-https,
resourceInUseByAnotherResource". Mocked `terraform test` cannot see this (Research Gate 86331: mocked tests miss what only
shows at apply). `create_before_destroy` on the deleted resource inverts the order, so the dependent updates first.

It reads the JSON of a saved plan (`terraform show -json plan.out`): every resource updated in place whose prior state
`depends_on` names a resource the plan deletes is a problem, unless that resource's block in the repo's .tf files sets
`create_before_destroy = true`.

    terraform plan -out plan.out && terraform show -json plan.out > plan.json
    python scripts/plan_order.py plan.json [TF_DIR]     # exit 1 on any unsafe delete, a markdown report
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

CBD = re.compile(r"lifecycle\s*\{[^{}]*create_before_destroy\s*=\s*true", re.S)


def _base(address: str) -> str:
    """google_x.name["k"] -> google_x.name (state depends_on and config blocks use the unindexed address)."""
    return re.sub(r"\[[^\]]*\]$", "", address)


def _state_resources(plan: dict):
    def walk(mod):
        yield from mod.get("resources", [])
        for child in mod.get("child_modules", []):
            yield from walk(child)
    root = ((plan.get("prior_state") or {}).get("values") or {}).get("root_module") or {}
    yield from walk(root)


def cbd_blocks(tf_dir: pathlib.Path) -> set[str]:
    """Unindexed addresses whose resource block sets lifecycle { create_before_destroy = true }."""
    out = set()
    for f in tf_dir.rglob("*.tf"):
        if ".terraform" in f.parts:
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'^resource\s+"([^"]+)"\s+"([^"]+)"\s*\{', text, re.M):
            depth, i = 0, m.end() - 1
            for j in range(i, len(text)):
                depth += {"{": 1, "}": -1}.get(text[j], 0)
                if depth == 0:
                    if CBD.search(text[i:j + 1]):
                        out.add(f"{m.group(1)}.{m.group(2)}")
                    break
    return out


def problems(plan: dict, protected: set[str]) -> list[str]:
    """One line per in-place update that Terraform would order after deleting something it depends on."""
    deleted = {_base(rc["address"]) for rc in plan.get("resource_changes", [])
               if rc.get("change", {}).get("actions") == ["delete"]}
    updated = {rc["address"] for rc in plan.get("resource_changes", [])
               if rc.get("change", {}).get("actions") == ["update"]}
    out = []
    for res in _state_resources(plan):
        if res.get("address") not in updated:
            continue
        for dep in res.get("depends_on", []):
            if _base(dep) in deleted and _base(dep) not in protected:
                out.append(f"{res['address']} is updated in place but depends on {_base(dep)}, which this plan deletes "
                           f"first: add lifecycle {{ create_before_destroy = true }} to {_base(dep)}")
    return sorted(set(out))


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    plan = json.loads(pathlib.Path(argv[0]).read_text(encoding="utf-8"))
    tf_dir = pathlib.Path(argv[1]) if len(argv) > 1 else pathlib.Path(".")
    found = problems(plan, cbd_blocks(tf_dir))
    if found:
        print("### Terraform plan order: ❌ an apply would stop half way\n")
        print("\n".join(f"- {p}" for p in found))
        return 1
    print("### Terraform plan order: ✅ no update waits on a delete of something it uses")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
