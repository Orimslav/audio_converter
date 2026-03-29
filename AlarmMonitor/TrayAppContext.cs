using System;
using System.Drawing;
using System.Threading;
using System.Windows.Forms;

namespace AlarmMonitor;

public sealed class TrayAppContext : ApplicationContext
{
    private readonly NotifyIcon _tray;
    private readonly SoundService _sound = new();
    private readonly AlarmStateMachine _alarmSm = new();
    private readonly ModbusMonitor _modbus;

    private readonly SynchronizationContext _ui;

    private readonly Icon _iconOnline;
    private readonly Icon _iconOffline;

    private AlarmForm? _alarm;

    public TrayAppContext()
    {
        // UI thread context (critical for WinForms)
        _ui = SynchronizationContext.Current ?? new WindowsFormsSynchronizationContext();

        _iconOnline  = IconFactory.CreateLightningIcon(Color.Gold); // 🟡 online
        _iconOffline = IconFactory.CreateLightningIcon(Color.Gray); // ⚪ offline

        _modbus = new ModbusMonitor(
            ip: "10.10.10.10",
            port: 502,
            coilAddress: 3,
            pollMs: 150);

        var menu = new ContextMenuStrip();
        menu.Items.Add(new ToolStripMenuItem("Exit", null, (_, _) => ExitApplication()));

        _tray = new NotifyIcon
        {
            Text = "Alarm Monitor (starting)",
            Icon = _iconOffline,     // start as offline
            Visible = true,
            ContextMenuStrip = menu
        };

        // Modbus → state machine (background thread is OK)
        _modbus.CoilValueReceived += v => _alarmSm.OnPolledValue(v);

        // Connection status → switch to UI thread
        _modbus.ConnectionStateChanged += online =>
        {
            _ui.Post(_ =>
            {
                if (online)
                {
                    _tray.Text = "Alarm Monitor (online)";
                    _tray.Icon = _iconOnline;
                }
                else
                {
                    _tray.Text = "Alarm Monitor (offline)";
                    _tray.Icon = _iconOffline;
                }
            }, null);
        };

        // State machine → UI + sound (always via UI thread)
        _alarmSm.AlarmActivated += () => _ui.Post(_ => OnAlarmActivated(), null);
        _alarmSm.AlarmCleared   += () => _ui.Post(_ => OnAlarmCleared(), null);
        _alarmSm.AlarmMuted     += () => _ui.Post(_ => OnAlarmMuted(), null);

        _modbus.Start();
    }

    private void OnAlarmActivated()
    {
        // Already open – just bring to front
        if (_alarm != null && !_alarm.IsDisposed)
        {
            _alarm.BringToFront();
            _alarm.Activate();
            return;
        }

        _sound.StartLoop();

        // mute button in AlarmForm calls this callback
        _alarm = new AlarmForm("!!! Alarm !!!", onAck: () => _alarmSm.AckMute());

        _alarm.Show();
        _alarm.BringToFront();
        _alarm.Activate();
    }

    private void OnAlarmMuted()
    {
        _sound.Stop(); // mute = stop sound only
    }

    private void OnAlarmCleared()
    {
        _sound.Stop();
        try { _alarm?.Close(); } catch { }
        _alarm = null;
    }

    private void ExitApplication()
    {
        _modbus.Stop();
        try { _alarm?.Close(); } catch { }
        _sound.Stop();

        _tray.Visible = false;
        _tray.Dispose();
        ExitThread();
    }
}
