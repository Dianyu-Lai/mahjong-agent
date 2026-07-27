use mahjong_agent_core::protocol::Tile;
use mahjong_agent_core::rules::{calculate_shanten, calculate_ukeire};
use std::hint::black_box;
use std::time::Instant;

fn main() {
    let hand: Vec<Tile> = [
        "1m", "2m", "3m", "4m", "5m", "6m", "7p", "8p", "9p", "2s", "2s", "E", "E",
    ]
    .iter()
    .map(|value| value.parse().expect("benchmark hand is valid"))
    .collect();

    let shanten_iters = 20_000;
    let ukeire_iters = 2_000;

    let mut checksum = 0i64;
    let started = Instant::now();
    for _ in 0..shanten_iters {
        let result = calculate_shanten(black_box(&hand)).expect("shanten should calculate");
        checksum += result.best as i64;
    }
    let elapsed = started.elapsed();
    println!(
        "shanten: iterations={shanten_iters} total_ms={:.3} ns_per_op={:.1} checksum={checksum}",
        elapsed.as_secs_f64() * 1000.0,
        elapsed.as_nanos() as f64 / shanten_iters as f64,
    );

    let mut checksum = 0usize;
    let started = Instant::now();
    for _ in 0..ukeire_iters {
        let result = calculate_ukeire(black_box(&hand), None).expect("ukeire should calculate");
        checksum += result.len();
    }
    let elapsed = started.elapsed();
    println!(
        "ukeire: iterations={ukeire_iters} total_ms={:.3} ns_per_op={:.1} checksum={checksum}",
        elapsed.as_secs_f64() * 1000.0,
        elapsed.as_nanos() as f64 / ukeire_iters as f64,
    );
}
