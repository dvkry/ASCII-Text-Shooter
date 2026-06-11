use crossbeam_channel::{bounded, Receiver, Sender};
use rodio::source::{SineWave, Source};
use rodio::{OutputStream, Sink};
use std::f32::consts::PI;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::thread;
use std::time::Duration;

#[derive(Clone, Copy, Debug)]
pub enum SfxKind {
    Shoot,
    EnemyHit,
    Explosion,
    Powerup,
    PlayerHit,
    BossHit,
    BossIntro,
    LevelClear,
}

pub enum AudioCommand {
    PlaySfx(SfxKind),
    PlayMusic(u8),
    SetMute(bool),
}

pub struct AudioHandle {
    tx: Sender<AudioCommand>,
}

impl AudioHandle {
    pub fn send(&self, cmd: AudioCommand) {
        let _ = self.tx.send(cmd);
    }
}

pub fn spawn_audio(mute: bool) -> AudioHandle {
    let (tx, rx) = bounded(64);
    let muted = Arc::new(AtomicBool::new(mute));
    let muted_clone = muted.clone();

    thread::spawn(move || {
        if let Ok((_stream, handle)) = OutputStream::try_default() {
            let sink = Sink::try_new(&handle).ok();
            if let Some(sink) = sink {
                audio_thread(rx, sink, muted_clone);
            }
        }
    });

    AudioHandle { tx }
}

fn audio_thread(rx: Receiver<AudioCommand>, sink: Sink, muted: Arc<AtomicBool>) {
    let mut music_sink: Option<Sink> = None;

    loop {
        match rx.recv_timeout(Duration::from_millis(50)) {
            Ok(AudioCommand::SetMute(m)) => {
                muted.store(m, Ordering::Relaxed);
            }
            Ok(AudioCommand::PlaySfx(kind)) => {
                if !muted.load(Ordering::Relaxed) {
                    play_sfx(&sink, kind);
                }
            }
            Ok(AudioCommand::PlayMusic(track)) => {
                if let Some(ms) = music_sink.take() {
                    ms.stop();
                }
                if !muted.load(Ordering::Relaxed) {
                    if let Some(ms) = sink.try_clone().ok() {
                        play_music_loop(ms, track);
                        music_sink = Some(ms);
                    }
                }
            }
            Err(crossbeam_channel::RecvTimeoutError::Timeout) => {}
            Err(crossbeam_channel::RecvTimeoutError::Disconnected) => break,
        }
    }
}

fn play_sfx(sink: &Sink, kind: SfxKind) {
    let (freq, dur_ms) = match kind {
        SfxKind::Shoot => (880.0, 50),
        SfxKind::EnemyHit => (220.0, 80),
        SfxKind::Explosion => (110.0, 200),
        SfxKind::Powerup => (523.0, 150),
        SfxKind::PlayerHit => (55.0, 300),
        SfxKind::BossHit => (165.0, 100),
        SfxKind::BossIntro => (80.0, 500),
        SfxKind::LevelClear => (440.0, 400),
    };
    let source = SineWave::new(freq)
        .take_duration(Duration::from_millis(dur_ms))
        .amplify(0.15);
    sink.append(source);
}

fn play_music_loop(sink: Sink, track: u8) {
    thread::spawn(move || {
        let bpm = 120 + track as u32 * 8;
        let beat = Duration::from_millis(60_000 / bpm);
        let notes: [f32; 8] = match track {
            0 => [262.0, 294.0, 330.0, 349.0, 392.0, 349.0, 330.0, 294.0],
            1 => [196.0, 220.0, 247.0, 262.0, 247.0, 220.0, 196.0, 175.0],
            2 => [330.0, 392.0, 440.0, 392.0, 330.0, 294.0, 262.0, 294.0],
            3 => [392.0, 440.0, 494.0, 523.0, 494.0, 440.0, 392.0, 349.0],
            _ => [523.0, 587.0, 659.0, 698.0, 659.0, 587.0, 523.0, 494.0],
        };
        loop {
            for &n in &notes {
                let src = SineWave::new(n)
                    .take_duration(beat)
                    .amplify(0.08)
                    .take_duration(beat);
                sink.append(src);
                sink.sleep_until_end();
            }
        }
    });
}
