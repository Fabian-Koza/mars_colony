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


# Gilt für BEIDE Gruppen (mit und ohne Rolle) -> fairer Vergleich
RATIONALE_INSTRUCTION = (
    'Add a field "rationale" to your JSON action with one short sentence '
    "explaining why you chose it.\n"
    'Example: {"type":"rest","rationale":"My energy is low, I need to recover."}'
)


def role_block(role: dict) -> str:
    """Baut den Rollen-Text, der unten an den System-Prompt angehängt wird."""
    return (
        f"YOUR CREW ROLE: {role['name']} ({role['role']})\n"
        f"{role['persona']}\n\n"
        "Your role shapes your priorities, but the rules above always apply.\n"
        + RATIONALE_INSTRUCTION
    )


class RolePolicy(LLMPolicy):
    """Wie Fabians LLMPolicy, plus Crew-Rolle und Begründung im System-Prompt.

    roles = {}  -> Vergleichsgruppe "plain": keine Rolle, aber trotzdem
                   Begründung. So unterscheiden sich beide Gruppen NUR in der Rolle.
    """

    def __init__(self, client, agent_id: str, roles: dict, **kwargs):
        # Alles Normale erledigt Fabians Konstruktor (Verlauf, Log, Worldbook ...)
        super().__init__(client, agent_id, **kwargs)
        # Unsere Ergänzung: die Rolle dieses Agenten (None, falls keine definiert)
        self.role = roles.get(agent_id)

    def _system(self, obs: dict) -> str:
        # 1) Fabians kompletter System-Prompt (Regelwerk) bleibt unverändert
        base = super()._system(obs)
        # 2) Ohne Rolle -> nur die Bitte um eine Begründung
        if not self.role:
            return base + "\n\n" + RATIONALE_INSTRUCTION
        # 3) Mit Rolle -> Rollen-Text + Bitte um Begründung
        return base + "\n\n" + role_block(self.role)


if __name__ == "__main__":
    # Test ohne LLM: zeigt das Ende des System-Prompts für beide Gruppen
    for label, roles in [("MIT ROLLE", load_roles()), ("PLAIN", {})]:
        for agent_id in ["a1", "a2", "a3", "a4"]:
            policy = RolePolicy(client=None, agent_id=agent_id, roles=roles)
            last_lines = policy._system({}).splitlines()[-7:]
            print(f"===== {label} {agent_id} =====")
            print("\n".join(last_lines))
            print()
