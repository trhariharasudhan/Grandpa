from grandpa.brain.prompt.identity import FRIENDLY_HELLO, drop_help_desk_filler


def test_greeting_plus_filler_becomes_a_friendly_hello():
    assert drop_help_desk_filler("Hello! How can I assist you today?") == FRIENDLY_HELLO


def test_filler_at_the_end_is_dropped_and_the_answer_kept():
    reply = "It's 26 degrees in Salem right now. Let me know if you need anything else!"
    assert drop_help_desk_filler(reply) == "It's 26 degrees in Salem right now."


def test_is_there_anything_else_is_dropped():
    reply = "Done, notepad is open. Is there anything else I can help you with?"
    assert drop_help_desk_filler(reply) == "Done, notepad is open."


def test_a_normal_reply_is_unchanged():
    reply = "Ah, nice! How was the trip?"
    assert drop_help_desk_filler(reply) == reply


def test_a_real_question_about_help_is_not_touched_mid_sentence():
    reply = "You asked how I can help with the budget: I can total it for you."
    assert drop_help_desk_filler(reply) == reply


def test_empty_reply_is_left_alone():
    assert drop_help_desk_filler("") == ""
