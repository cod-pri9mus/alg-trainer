using System.Runtime.InteropServices;

internal sealed class TrainerWindow : Form
{
    private const int WsCaption = 0x00C00000;
    private const int WmGetMinMaxInfo = 0x0024;
    private const int WmNcCalcSize = 0x0083;
    private const int WmNcPaint = 0x0085;
    private const int DwmNcRenderingPolicy = 2;
    private const int DwmUseWindowStyle = 0;
    private const int DwmDisableNcRendering = 1;
    private const uint WmNcLButtonDown = 0x00A1;
    private const int HtCaption = 2;

    public TrainerWindow()
    {
        Text = "AlgTrain";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        ClientSize = new Size(1280, 820);
        MinimumSize = new Size(750, 540);
        StartPosition = FormStartPosition.CenterScreen;
        BackColor = Color.FromArgb(17, 19, 24);
        ForeColor = Color.FromArgb(235, 237, 243);

        var caption = new Panel { Dock = DockStyle.Top, Height = 32 };
        var label = new Label { Text = Text, Dock = DockStyle.Fill, Padding = new Padding(10, 0, 0, 0),
                                TextAlign = ContentAlignment.MiddleLeft };
        caption.Controls.Add(label);
        var close = CaptionButton("\uE8BB", "Закрыть", Color.FromArgb(196, 43, 28), Close);
        var maximize = CaptionButton("\uE922", "Развернуть", Color.FromArgb(45, 49, 59), ToggleMaximize);
        var minimize = CaptionButton("\uE921", "Свернуть", Color.FromArgb(45, 49, 59),
                                     () => WindowState = FormWindowState.Minimized);
        caption.Controls.Add(minimize);
        caption.Controls.Add(maximize);
        caption.Controls.Add(close);
        Controls.Add(caption);

        Resize += (_, _) =>
        {
            var maximized = WindowState == FormWindowState.Maximized;
            maximize.Text = maximized ? "\uE923" : "\uE922";
            maximize.AccessibleName = maximized ? "Восстановить" : "Развернуть";
            UpdateFrameRendering();
        };
        label.MouseDown += (_, e) =>
        {
            if (e.Button != MouseButtons.Left) return;
            if (e.Clicks == 2)
            {
                ToggleMaximize();
                return;
            }
            ReleaseCapture();
            SendMessage(Handle, WmNcLButtonDown, HtCaption, 0);
        };
        WindowState = FormWindowState.Maximized;
    }

    protected override void OnHandleCreated(EventArgs e)
    {
        base.OnHandleCreated(e);
        UpdateFrameRendering();
    }

    private void UpdateFrameRendering()
    {
        if (!IsHandleCreated || WindowState == FormWindowState.Minimized) return;
        var policy = WindowState == FormWindowState.Maximized ? DwmDisableNcRendering : DwmUseWindowStyle;
        DwmSetWindowAttribute(Handle, DwmNcRenderingPolicy, ref policy, sizeof(int));
    }

    protected override CreateParams CreateParams
    {
        get
        {
            var result = base.CreateParams;
            result.Style &= ~WsCaption;
            return result;
        }
    }

    protected override void WndProc(ref Message message)
    {
        if (message.Msg == WmGetMinMaxInfo && message.LParam != 0)
        {
            base.WndProc(ref message);
            var screen = Screen.FromHandle(message.HWnd);
            var work = screen.WorkingArea;
            var limits = Marshal.PtrToStructure<MinMaxInfo>(message.LParam);
            limits.MaxPosition = new Point(work.Left - screen.Bounds.Left, work.Top - screen.Bounds.Top);
            limits.MaxSize = new Point(work.Width, work.Height);
            Marshal.StructureToPtr(limits, message.LParam, false);
            return;
        }
        if ((message.Msg == WmNcCalcSize || message.Msg == WmNcPaint) && WindowState == FormWindowState.Maximized)
        {
            // The maximized bounds already exclude the taskbar and resize frame.
            message.Result = 0;
            return;
        }
        if (message.Msg == WmNcCalcSize && message.LParam != 0 && WindowState == FormWindowState.Normal)
        {
            // Extend the painted caption through the top of the resize frame.
            // The first RECT is present for both forms of WM_NCCALCSIZE.
            var top = Marshal.ReadInt32(message.LParam, sizeof(int));
            base.WndProc(ref message);
            Marshal.WriteInt32(message.LParam, sizeof(int), top);
            return;
        }
        base.WndProc(ref message);
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct MinMaxInfo
    {
        public Point Reserved;
        public Point MaxSize;
        public Point MaxPosition;
        public Point MinTrackSize;
        public Point MaxTrackSize;
    }

    private void ToggleMaximize() => WindowState = WindowState == FormWindowState.Maximized
        ? FormWindowState.Normal : FormWindowState.Maximized;

    private Button CaptionButton(string glyph, string name, Color hover, Action action)
    {
        var button = new WindowButton { Text = glyph, AccessibleName = name, Dock = DockStyle.Right,
                                        Width = 46, FlatStyle = FlatStyle.Flat, BackColor = BackColor,
                                        Font = new Font("Segoe MDL2 Assets", 10), TabStop = false };
        button.FlatAppearance.BorderSize = 0;
        button.FlatAppearance.MouseOverBackColor = hover;
        button.FlatAppearance.MouseDownBackColor = hover;
        button.Click += (_, _) => action();
        return button;
    }

    private sealed class WindowButton : Button
    {
        public WindowButton()
        {
            // TabStop alone still lets a mouse click take focus from the timer.
            SetStyle(ControlStyles.Selectable, false);
        }
    }

    [DllImport("user32.dll")]
    private static extern bool ReleaseCapture();

    [DllImport("dwmapi.dll")]
    private static extern int DwmSetWindowAttribute(nint window, int attribute, ref int value, int size);

    [DllImport("user32.dll", EntryPoint = "SendMessageW")]
    private static extern nint SendMessage(nint window, uint message, nint wParam, nint lParam);
}
