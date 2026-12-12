import json

from conftest import FakeClient, response, text_block, tool_block

from sqlbot.agent import SQLAgent, history_from_turns


def test_answers_after_running_sql(con):
    client = FakeClient([
        response(tool_block("SELECT count(*) AS n FROM workorders WHERE lifecycle = 'Open'",
                            purpose="Count open backlog")),
        response(text_block("There are 2 open work orders.")),
    ])
    result = SQLAgent(client, con, model="test-model").ask("How big is the open backlog?")

    assert result.answer == "There are 2 open work orders."
    assert len(result.queries) == 1
    assert result.queries[0].result["rows"] == [[2]]
    assert result.queries[0].purpose == "Count open backlog"
    assert result.steps == 2
    assert result.input_tokens == 200 and result.output_tokens == 40

    # The second request must carry the tool result back to the model.
    tool_turn = client.requests[1]["messages"][-1]
    assert tool_turn["role"] == "user"
    payload = tool_turn["content"][0]
    assert payload["type"] == "tool_result" and payload["tool_use_id"] == "tu_1"
    assert json.loads(payload["content"])["rows"] == [[2]]
    assert payload["is_error"] is False


def test_system_prompt_has_schema_and_is_cached(con):
    client = FakeClient([response(text_block("ok"))])
    SQLAgent(client, con, model="test-model").ask("hi")
    system = client.requests[0]["system"][0]
    assert "workorders" in system["text"]
    assert system["cache_control"] == {"type": "ephemeral"}
    assert client.requests[0]["tools"][0]["name"] == "run_sql"


def test_sql_errors_are_sent_back_so_the_model_can_retry(con):
    client = FakeClient([
        response(tool_block("SELECT bad_column FROM workorders", id_="a")),
        response(tool_block("SELECT count(*) FROM workorders", id_="b")),
        response(text_block("There are 8 work orders.")),
    ])
    result = SQLAgent(client, con, model="test-model").ask("How many work orders?")

    assert result.answer == "There are 8 work orders."
    assert "error" in result.queries[0].result
    first_tool_result = client.requests[1]["messages"][-1]["content"][0]
    assert first_tool_result["is_error"] is True


def test_unsafe_sql_from_the_model_is_rejected_not_run(con):
    client = FakeClient([
        response(tool_block("DROP TABLE workorders")),
        response(text_block("I can only read data.")),
    ])
    result = SQLAgent(client, con, model="test-model").ask("Delete everything")
    assert result.queries[0].result["error"].startswith("Query rejected")
    assert con.execute("SELECT count(*) FROM workorders").fetchone()[0] == 8


def test_stops_after_max_steps(con):
    loop = [response(tool_block("SELECT 1 FROM workorders LIMIT 1", id_=f"t{i}")) for i in range(3)]
    result = SQLAgent(FakeClient(loop), con, model="test-model", max_steps=3).ask("loop forever")
    assert result.stopped_early
    assert result.steps == 3


def test_follow_up_questions_include_history(con):
    client = FakeClient([response(text_block("Ward 1 had 2."))])
    history = history_from_turns([("How many potholes?", "There were 3.")])
    SQLAgent(client, con, model="test-model").ask("Which ward had most?", history)
    roles = [m["role"] for m in client.requests[0]["messages"]]
    assert roles == ["user", "assistant", "user"]


def test_empty_text_blocks_are_not_sent_back(con):
    client = FakeClient([
        response(text_block(""), tool_block("SELECT count(*) FROM workorders")),
        response(text_block("There are 8 work orders.")),
    ])
    SQLAgent(client, con, model="test-model").ask("How many?")
    assistant_turn = client.requests[1]["messages"][-2]
    assert assistant_turn["role"] == "assistant"
    assert [b["type"] for b in assistant_turn["content"]] == ["tool_use"]
