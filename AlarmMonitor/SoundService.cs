using System.Media;

namespace AlarmMonitor;

public sealed class SoundService
{
    private readonly SoundPlayer _player = new();
    private bool _playing;

    public SoundService(string wavPath = "alarm.wav")
    {
        _player.SoundLocation = wavPath;
        try { _player.LoadAsync(); } catch { }
    }

    public void StartLoop()
    {
        if (_playing) return;
        _playing = true;
        try { _player.PlayLooping(); } catch { _playing = false; }
    }

    public void Stop()
    {
        if (!_playing) return;
        _playing = false;
        try { _player.Stop(); } catch { }
    }
}
