use crate::error::{CoreError, Result};
use crate::protocol::MjaiEvent;
use crate::state::TableState;
use serde_json::Value;

pub fn load_mjai_jsonl(text: &str) -> Result<Vec<MjaiEvent>> {
    let mut events = Vec::new();
    for (line_number, line) in text.lines().enumerate() {
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let raw: Value = serde_json::from_str(trimmed).map_err(|error| {
            CoreError::new(format!(
                "invalid JSONL at line {}: {error}",
                line_number + 1
            ))
        })?;
        events.push(MjaiEvent::from_value(raw)?);
    }
    Ok(events)
}

pub fn replay_events(events: &[MjaiEvent]) -> TableState {
    let mut table = TableState::new();
    for event in events {
        table.update(event);
    }
    table
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn loads_and_replays_jsonl() {
        let events = load_mjai_jsonl(
            r#"
{"type":"start_kyoku","oya":0,"tehais":[["1m"],[],[],[]]}
{"type":"tsumo","actor":0,"pai":"2m"}
{"type":"dahai","actor":0,"pai":"2m"}
"#,
        )
        .unwrap();
        let table = replay_events(&events);
        assert_eq!(table.players[0].hand.len(), 1);
        assert_eq!(table.turn, 1);
    }
}
