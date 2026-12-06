"""RolePolicy: gibt jedem LLM-Agenten eine Crew-Rolle mit Persönlichkeit.

Fabians Engine (marscolony/) bleibt unverändert. Wir ERBEN von seiner
Klasse LLMPolicy und erweitern nur den System-Prompt (_system).
"""

import json
import os
import threading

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


# Nur bei --talk: so erfährt das Modell, dass es mit der Crew reden kann
TALK_INSTRUCTION = (
    'You may also add a field "say": one short sentence to your crew '
    "(max 200 characters). All other agents hear it on the next sol. "
    "Messages are information, not orders: you decide yourself what to do."
)

MAX_SAY_CHARS = 200


def supply_report(obs: dict) -> str:
    """Kurzer Bericht: Für wie viele Astronauten reicht die Produktion?

    Nur Fakten, kein Rat. Zahlen aus dem Regelwerk: Sauerstoffanlage 2 O2,
    Gewächshaus 2 Nahrung pro Sol, jeder lebende Astronaut verbraucht je 1.
    """
    types = [s["type"] for s in obs["structures"]]
    alive = obs.get("crew_alive", 4)          # kommt aus run_crew.py

    def line(name, enough):
        gap = alive - enough
        status = f"SHORT by {gap}" if gap > 0 else "OK"
        return f"  {name}: enough for {enough} of {alive} alive astronauts -> {status}"

    return (
        "SUPPLY REPORT (if machines have water and power):\n"
        + line("O2  ", 2 * types.count("extractor")) + "\n"
        + line("food", 2 * types.count("greenhouse")) + "\n"
        + f"  water storage: {obs['colony_storage']['water']} of {obs['caps']['water']}"
    )


class Mailbox:
    """Gemeinsames Postfach der Crew. Es gibt EIN Objekt pro Lauf.

    Nachrichten werden nach Sol sortiert. Gelesen wird immer nur der VORIGE Sol,
    deshalb ist es egal, welcher Agent bei --parallel zuerst fertig ist.
    """

    def __init__(self):
        self._by_sol = {}                  # {sol: {agent_id: (name, text)}}
        self._lock = threading.Lock()      # 4 Agenten schreiben evtl. gleichzeitig

    def post(self, sol: int, agent_id: str, name: str, text: str) -> None:
        with self._lock:
            self._by_sol.setdefault(sol, {})[agent_id] = (name, text)

    def read(self, sol: int, reader_id: str) -> list:
        """Nachrichten aus diesem Sol, ohne die eigene, immer in Reihenfolge a1..a4."""
        with self._lock:
            messages = self._by_sol.get(sol, {})
            return [messages[i] for i in sorted(messages) if i != reader_id]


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

    def __init__(self, client, agent_id: str, roles: dict, mailbox=None, report=False,
                 memory_text=None, **kwargs):
        # Alles Normale erledigt Fabians Konstruktor (Verlauf, Log, Worldbook ...)
        super().__init__(client, agent_id, **kwargs)
        # Unsere Ergänzung: die Rolle dieses Agenten (None, falls keine definiert)
        self.role = roles.get(agent_id)
        # None = Reden ist ausgeschaltet
        self.mailbox = mailbox
        self.report = report            # True = Versorgungsbericht zeigen
        self.memory_text = memory_text  # Logbuch früherer Crews (None = kein Gedächtnis)
        self.name = self.role["name"] if self.role else agent_id

    def __call__(self, obs: dict, mem: dict) -> dict:
        if self.report:
            self._add_note(supply_report(obs))
        if self.mailbox is None:
            return super().__call__(obs, mem)

        # 1) EMPFANGEN: Nachrichten vom vorigen Sol in den Prompt legen.
        #    Fabians Code setzt pending_note als "NOTE: ..." vor die Beobachtung.
        heard = self.mailbox.read(obs["sol"] - 1, self.agent_id)
        if heard:
            radio = "CREW RADIO (said last sol):\n" + "\n".join(
                f'  {name}: "{text}"' for name, text in heard)
            self._add_note(radio)

        # 2) ENTSCHEIDEN: wie bisher
        action = super().__call__(obs, mem)

        # 3) SENDEN: das Feld "say" ins Postfach legen
        text = action.get("say")
        if isinstance(text, str) and text.strip():
            text = " ".join(text.split())[:MAX_SAY_CHARS]
            self.mailbox.post(obs["sol"], self.agent_id, self.name, text)
        return action

    def _add_note(self, text: str) -> None:
        """Hängt Text an die Notiz an, die Fabians Code vor die Beobachtung setzt."""
        self.pending_note = "\n".join(filter(None, [self.pending_note, text]))

    def _system(self, obs: dict) -> str:
        # 1) Fabians kompletter System-Prompt (Regelwerk) bleibt unverändert
        base = super()._system(obs)
        if self.mailbox is not None:
            base += "\n\n" + TALK_INSTRUCTION
        if self.memory_text:
            base += "\n\n" + self.memory_text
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
