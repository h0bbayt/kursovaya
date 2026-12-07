import json
from pathlib import Path

from django.db import migrations


def load_tickets(apps, schema_editor):
    Ticket = apps.get_model("trainer", "Ticket")
    Topic = apps.get_model("trainer", "Topic")
    Question = apps.get_model("trainer", "Question")
    database = schema_editor.connection.alias
    data_path = Path(__file__).resolve().parents[1] / "data" / "tickets.json"
    rows = json.loads(data_path.read_text(encoding="utf-8"))
    tickets = {
        n: Ticket.objects.using(database).create(number=n)
        for n in sorted({row["ticket"] for row in rows})
    }
    topics = {
        name: Topic.objects.using(database).create(name=name)
        for name in sorted({name for row in rows for name in row["topics"]})
    }
    for row in rows:
        names = row.pop("topics")
        question = Question.objects.using(database).create(ticket=tickets[row.pop("ticket")], **row)
        question.topics.set([topics[name] for name in names])


class Migration(migrations.Migration):
    dependencies = [("trainer", "0001_initial")]
    operations = [migrations.RunPython(load_tickets)]
