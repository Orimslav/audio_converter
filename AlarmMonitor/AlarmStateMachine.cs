using System;
using System.Threading;
using System.Threading.Tasks;

namespace AlarmMonitor;

public sealed class AlarmStateMachine
{
    public event Action? AlarmActivated;
    public event Action? AlarmCleared;
    public event Action? AlarmMuted;

    public bool IsActive { get; private set; }
    public bool IsMuted { get; private set; }

    private CancellationTokenSource? _clearDelayCts;
    private readonly TimeSpan _clearDelay = TimeSpan.FromSeconds(3);



    public void OnPolledValue(bool value)
    {
        // 🔴 Alarm triggered
        if (value)
        {
            CancelClearDelay();

            if (!IsActive)
            {
                IsActive = true;
                IsMuted = false;
                AlarmActivated?.Invoke();
            }

            return;
        }

        // 🟢 coil = 0 → start delayed clear
        if (!value && IsActive)
        {
            StartClearDelay();
        }
    }

    public void AckMute()
    {
        if (!IsActive || IsMuted)
            return;

        IsMuted = true;
        AlarmMuted?.Invoke();
    }

    private void StartClearDelay()
    {
        // already running – do nothing
        if (_clearDelayCts != null)
            return;

        _clearDelayCts = new CancellationTokenSource();
        var token = _clearDelayCts.Token;

        Task.Run(async () =>
        {
            try
            {
                await Task.Delay(_clearDelay, token);

                // delay elapsed without interruption
                IsActive = false;
                IsMuted = false;
                _clearDelayCts = null;
                AlarmCleared?.Invoke();
            }
            catch (TaskCanceledException)
            {
                // alarm came back → cancel clear
            }
        });
    }

    private void CancelClearDelay()
    {
        if (_clearDelayCts == null)
            return;

        _clearDelayCts.Cancel();
        _clearDelayCts = null;
    }
}
