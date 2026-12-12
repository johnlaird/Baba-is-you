"""`BabaConnector`: the factory's `SoarEnvConnector`, plus keyed collections.

Objects are created and destroyed during an episode (a rock sinks, a rock turns
into a flag), and rules form and break. The factory's connector projects only
scalars and a fixed grid, so it cannot add or remove a member (pattern gap G-7).
This subclass adds exactly that and nothing else; scalars, command status,
caps and `^gameover` all stay in the general code (C-19).

Discipline (C-13, pattern section 3.5):

* one `^object` identifier per engine object, stable for the object's life;
  its `^x ^y ^dir` are updated in place and its `^property` set is diffed;
* a member is added when it appears and removed when it disappears, which is a
  membership change, not churn;
* nothing is written from the output handler; all writes happen in the input
  phase (C-16).
"""

from __future__ import annotations

from pysoarlib.SoarWME import SoarWME

from harness.connector import SoarEnvConnector


class _Member:
    """One identifier under a parent, with scalar children and set-valued ones."""

    def __init__(self, parent_id, attribute: str, facts: dict) -> None:
        self.id = parent_id.CreateIdWME(attribute)
        self.scalars: dict[str, SoarWME] = {}
        self.sets: dict[str, dict[str, object]] = {}
        self.update(facts)

    def update(self, facts: dict) -> None:
        for name, value in facts.items():
            if isinstance(value, (list, tuple, set)):
                current = self.sets.setdefault(name, {})
                wanted = {str(v) for v in value}
                for v in list(current):
                    if v not in wanted:
                        current.pop(v).DestroyWME()
                for v in sorted(wanted - set(current)):
                    current[v] = self.id.CreateStringWME(name, v)
            elif name in self.scalars:
                self.scalars[name].set_value(value)
                self.scalars[name].update_wm()
            else:
                wme = SoarWME(name, value)
                wme.add_to_wm(self.id)
                self.scalars[name] = wme

    def destroy(self) -> None:
        self.id.DestroyWME()


class KeyedCollection:
    """Members keyed by a stable environment key, synced each input phase."""

    def __init__(self, attribute: str) -> None:
        self.attribute = attribute
        self.members: dict[object, _Member] = {}
        self.created = 0
        self.removed = 0

    def sync(self, parent_id, wanted: dict) -> None:
        for key in list(self.members):
            if key not in wanted:
                self.members.pop(key).destroy()
                self.removed += 1
        for key, facts in wanted.items():
            member = self.members.get(key)
            if member is None:
                self.members[key] = _Member(parent_id, self.attribute, facts)
                self.created += 1
            else:
                member.update(facts)

    def clear(self) -> None:
        self.members.clear()


class BabaConnector(SoarEnvConnector):
    def __init__(self, client, adapter, **kwargs) -> None:
        super().__init__(client, adapter, **kwargs)
        self.objects = KeyedCollection("object")
        self.rules = KeyedCollection("rule")

    def on_init_soar(self) -> None:
        super().on_init_soar()
        self.objects.clear()
        self.rules.clear()

    def on_input_phase(self, input_link) -> None:
        super().on_input_phase(input_link)
        parent = self._observation_id
        objects = {k: {"id": k, **v} for k, v in self.adapter.objects().items()}
        self.objects.sync(parent, objects)
        self.rules.sync(parent, self.adapter.rules())

    def _terminal_reason(self) -> str:
        return f"level {self.adapter.env.state.status}"
