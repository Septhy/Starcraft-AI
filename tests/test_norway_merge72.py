"""Trial 72, where its two fixes meet (docs/norway-notes.md).

The mines' job now picks its Vultures and clears the camp a box a turn,
with the other jobs' turns in between; and a retake of Finland gathers
every man standing at the gathering places, the camp among them. A
gathering begun between two turns of the camp's clearing would box the
men that clearing has still to send, and the clearing would then send
men of the new army's keys back to Kiruna. So the count of the
gathering places waits while the mines' job is at those two stages, and
never for ever.
"""
from bot import norway
from tests.test_norway import retake_jobs


def test_a_gathering_waits_while_the_mines_job_clears_the_camp(monkeypatch):
    m, w, st, jobs, ctx = retake_jobs(monkeypatch, kiruna=10, camp=6)
    assert norway._again_due(ctx)                   # (the mines' five have gone)
    st.extras = True
    for stage in ("vultures", "camp"):
        st.mine_stage, st.spawn_began = stage, w.now()
        assert not norway._again_due(ctx), stage
        w.sleep(norway.MINES_PICK_MOST / 2)
        assert not norway._again_due(ctx), stage
        # ... but never for ever: a mines' job that does not get on does
        # not hold the retake back
        w.sleep(norway.MINES_PICK_MOST / 2 + 1)
        assert norway._again_due(ctx), stage
    # the camp cleared: the wait that was there before, for the five to
    # leave the camp (the Light Tanks they stand among cannot be told from
    # them until then)
    st.mine_stage, st.mine_round, st.mine_next = "mines", 0, w.now() + 4
    assert not norway._again_due(ctx)
    st.mine_round = 1
    assert norway._again_due(ctx)


def test_the_gathering_does_not_start_between_two_turns_of_the_camps_clearing(monkeypatch):
    """The chooser itself: with the mines' job at the camp, the job
    "Finland again" has no turn, whatever the clock says; once the camp
    is cleared and the five have set off, it has."""
    m, w, st, jobs, ctx = retake_jobs(monkeypatch, kiruna=10, camp=6)
    again = jobs.by_name["Finland again"]
    st.extras = True
    st.mine_stage, st.spawn_began = "camp", w.now()
    assert not again.applies(ctx)
    st.mine_stage, st.mine_round = "mines", 1
    assert again.applies(ctx)
