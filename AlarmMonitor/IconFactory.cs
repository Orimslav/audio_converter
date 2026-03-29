using System.Drawing;

namespace AlarmMonitor;

public static class IconFactory
{
    public static Icon CreateLightningIcon(Color color)
    {
        using var bmp = new Bitmap(16, 16);
        using var g = Graphics.FromImage(bmp);
        g.Clear(Color.Transparent);

        // kruh
        using (var bg = new SolidBrush(color))
            g.FillEllipse(bg, 1, 1, 14, 14);

        // blesk
        var bolt = new[]
        {
            new Point(8, 2),
            new Point(6, 8),
            new Point(9, 8),
            new Point(7, 14),
            new Point(11, 7),
            new Point(8, 7),
        };

        using (var b = new SolidBrush(Color.Black))
            g.FillPolygon(b, bolt);

        return Icon.FromHandle(bmp.GetHicon());
    }
}
