use crate::error::{CoreError, Result};
use crate::protocol::Tile;
use serde_json::Value;

#[derive(Clone, Debug, PartialEq)]
pub struct MjaiEvent {
    pub event_type: String,
    pub actor: Option<usize>,
    pub target: Option<usize>,
    pub pai: Option<Tile>,
    pub consumed: Vec<Tile>,
    pub tehais: Vec<Vec<Tile>>,
    pub scores: Option<Vec<i32>>,
    pub bakaze: Option<String>,
    pub kyoku: Option<u8>,
    pub honba: Option<u8>,
    pub kyotaku: Option<u8>,
    pub oya: Option<usize>,
    pub dora_marker: Option<Tile>,
    pub tsumogiri: Option<bool>,
    pub raw: Value,
}

impl MjaiEvent {
    pub fn from_value(raw: Value) -> Result<Self> {
        let object = raw
            .as_object()
            .ok_or_else(|| CoreError::new("mjai event must be a JSON object"))?;
        let event_type = object
            .get("type")
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_string();

        Ok(Self {
            event_type,
            actor: value_usize(object.get("actor")),
            target: value_usize(object.get("target")),
            pai: parse_tile_value(object.get("pai"))?,
            consumed: parse_tile_list(object.get("consumed"))?,
            tehais: parse_tehais(object.get("tehais"))?,
            scores: parse_i32_list(object.get("scores")),
            bakaze: object
                .get("bakaze")
                .and_then(Value::as_str)
                .map(str::to_string),
            kyoku: value_u8(object.get("kyoku")),
            honba: value_u8(object.get("honba")),
            kyotaku: value_u8(object.get("kyotaku")),
            oya: value_usize(object.get("oya")),
            dora_marker: parse_tile_value(object.get("dora_marker"))?,
            tsumogiri: object.get("tsumogiri").and_then(Value::as_bool),
            raw,
        })
    }

    pub fn is_supported_type(&self) -> bool {
        matches!(
            self.event_type.as_str(),
            "start_kyoku"
                | "tsumo"
                | "dahai"
                | "chi"
                | "pon"
                | "daiminkan"
                | "ankan"
                | "kakan"
                | "dora"
                | "reach"
                | "reach_accepted"
                | "hora"
                | "ryukyoku"
                | "end_kyoku"
                | "end_game"
        )
    }
}

fn value_usize(value: Option<&Value>) -> Option<usize> {
    value.and_then(Value::as_u64).map(|number| number as usize)
}

fn value_u8(value: Option<&Value>) -> Option<u8> {
    value.and_then(Value::as_u64).map(|number| number as u8)
}

fn parse_i32_list(value: Option<&Value>) -> Option<Vec<i32>> {
    value.and_then(Value::as_array).map(|items| {
        items
            .iter()
            .filter_map(Value::as_i64)
            .map(|number| number as i32)
            .collect()
    })
}

fn parse_tile_value(value: Option<&Value>) -> Result<Option<Tile>> {
    match value.and_then(Value::as_str) {
        Some(text) => Ok(Some(text.parse()?)),
        None => Ok(None),
    }
}

fn parse_tile_list(value: Option<&Value>) -> Result<Vec<Tile>> {
    let Some(items) = value.and_then(Value::as_array) else {
        return Ok(Vec::new());
    };

    let mut tiles = Vec::new();
    for item in items {
        if let Some(text) = item.as_str() {
            tiles.push(text.parse()?);
        }
    }
    Ok(tiles)
}

fn parse_tehais(value: Option<&Value>) -> Result<Vec<Vec<Tile>>> {
    let Some(hands) = value.and_then(Value::as_array) else {
        return Ok(Vec::new());
    };

    let mut parsed = Vec::new();
    for hand in hands {
        parsed.push(parse_tile_list(Some(hand))?);
    }
    Ok(parsed)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn parses_start_kyoku_fields() {
        let event = MjaiEvent::from_value(json!({
            "type": "start_kyoku",
            "actor": 0,
            "tehais": [["1m"], [], [], []],
            "scores": [25000, 25000, 25000, 25000],
            "dora_marker": "E"
        }))
        .unwrap();

        assert_eq!(event.event_type, "start_kyoku");
        assert_eq!(event.actor, Some(0));
        assert_eq!(event.tehais[0][0].to_mjai(), "1m");
        assert_eq!(event.scores.as_ref().unwrap()[0], 25000);
        assert!(event.is_supported_type());
    }
}
