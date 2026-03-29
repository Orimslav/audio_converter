using System;
using System.Drawing;
using System.Windows.Forms;

namespace AlarmMonitor;

public sealed class AlarmForm : Form
{
    private readonly Action _onAck;

    public AlarmForm(string text, Action onAck)
    {
        _onAck = onAck;

        Text = "ALARM";
        TopMost = true;
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        MinimizeBox = false;
        Width = 900;
        Height = 350;

        var label = new Label
        {
            Text = text,
            Dock = DockStyle.Fill,
            TextAlign = ContentAlignment.MiddleCenter,
            Font = new Font(FontFamily.GenericSansSerif, 42, FontStyle.Bold)
        };

        var ack = new Button
        {
            Text = "🔇",
            Dock = DockStyle.Bottom,
            Height = 80,
            Font = new Font("Segoe UI Emoji", 28, FontStyle.Regular),
            FlatStyle = FlatStyle.Standard
        };        
        ack.Click += (_, _) => _onAck();

        Controls.Add(label);
        Controls.Add(ack);

        AcceptButton = ack; // Enter = ACK
    }
}
