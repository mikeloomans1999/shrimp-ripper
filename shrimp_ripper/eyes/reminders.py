import random


class ReminderManager:
    def __init__(self):
        # Default reminder messages inspired by Safe Eyes
        texts = [
            "Drink some water. Hydration is key!",
            "Take a deep breath. Relax your shoulders.",
            "Look at something 20 feet (6 meters) away for 20 seconds.",
            "Stand up and stretch for a moment.",
            "Roll your eyes and blink a few times.",
            "Walk a bit. Get that blood flowing!",
            "Close your eyes for a while and rest them.",
            "Lean back and relax your neck.",
            "Adjust your posture. Sit up straight!",
            "Coffee break? Or maybe just some tea?",
        ]
        self.reminders = [{"text": t, "enabled": True} for t in texts]
        self.last_reminder = None

    @property
    def messages(self):
        """Compatibility property for legacy code"""
        return [r["text"] for r in self.reminders]

    @messages.setter
    def messages(self, value):
        """Compatibility setter for legacy code"""
        # We try to preserve enabled state if text matches
        new_reminders = []
        for text in value:
            found = False
            for old in self.reminders:
                if old["text"] == text:
                    new_reminders.append(old)
                    found = True
                    break
            if not found:
                new_reminders.append({"text": text, "enabled": True})
        self.reminders = new_reminders

    def get_random_reminder(self):
        """Returns a random enabled reminder message, avoiding the last one shown."""
        enabled_messages = [r["text"] for r in self.reminders if r["enabled"]]
        if not enabled_messages:
            return "Take a break!"  # Fallback

        available_messages = [m for m in enabled_messages if m != self.last_reminder]
        if not available_messages:
            available_messages = enabled_messages

        reminder = random.choice(available_messages)
        self.last_reminder = reminder
        return reminder

    def add_message(self, message, enabled=True):
        """Adds a new custom reminder message."""
        if message not in self.messages:
            self.reminders.append({"text": message, "enabled": enabled})

    def remove_message(self, message):
        """Removes a reminder message."""
        if len(self.reminders) > 1:
            self.reminders = [r for r in self.reminders if r["text"] != message]
