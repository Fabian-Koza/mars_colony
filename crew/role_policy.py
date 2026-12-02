"""RolePolicy: gibt jedem LLM-Agenten eine Crew-Rolle mit Persönlichkeit.

Fabians Engine (marscolony/) bleibt unverändert. Wir ERBEN von seiner
Klasse LLMPolicy und erweitern nur den System-Prompt (_system).
"""

import json
import os

from marscolony.harness import LLMPolicy

# Standardpfad: roles.json liegt im selben Ordner wie diese Datei
ROLES_PATH = os.path.join(os.path.dirname(__file__), "roles.json")


def load_roles(path=None) -> dict:
    """Liest die Rollen aus roles.json -> {"a1": {...}, "a2": {...}, ...}"""
    with open(path or ROLES_PATH, encoding="utf-8") as f:
        return json.load(f)


def role_block(role: dict) -> str:
    """Baut den Rollen-Text, der unten an den System-Prompt angehängt wird."""
    return (
        f"YOUR CREW ROLE: {role['name']} ({role['role']})\n"
        f"{role['persona']}\n\n"
        "Your role shapes your priorities, but the rules above always apply.\n"
        'Add a field "rationale" to your JSON action with one short sentence '
        "explaining why you chose it.\n"
        'Example: {"type":"rest","rationale":"My energy is low, I need to recover."}'
    )


class RolePolicy(LLMPolicy):
    """Wie Fabians LLMPolicy, aber mit Crew-Rolle im System-Prompt."""

    def __init__(self, client, agent_id: str, roles: dict, **kwargs):
        # Alles Normale erledigt Fabians Konstruktor (Verlauf, Log, Worldbook ...)
        super().__init__(client, agent_id, **kwargs)
        # Unsere Ergänzung: die Rolle dieses Agenten (None, falls keine definiert)
        self.role = roles.get(agent_id)

    def _system(self, obs: dict) -> str:
        # 1) Fabians kompletter System-Prompt (Regelwerk) bleibt unverändert
        base = super()._system(obs)
        # 2) Ohne Rolle -> genau wie vorher
        if not self.role:
            return base
        # 3) Mit Rolle -> Rollen-Text unten anhängen
        return base + "\n\n" + role_block(self.role)


if __name__ == "__main__":
    # Test ohne LLM: nur zeigen, wie das Ende jedes System-Prompts aussieht
    roles = load_roles()
    for agent_id in ["a1", "a2", "a3", "a4"]:
        policy = RolePolicy(client=None, agent_id=agent_id, roles=roles)
        last_lines = policy._system({}).splitlines()[-7:]
        print(f"===== {agent_id} =====")
        print("\n".join(last_lines))
        print()
