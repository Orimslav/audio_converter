using System;
using System.Net.Sockets;
using System.Threading;
using System.Threading.Tasks;
using NModbus;

namespace AlarmMonitor;

public sealed class ModbusMonitor
{
    private readonly string _ip;
    private readonly int _port;
    private readonly ushort _coilAddress;
    private readonly int _pollMs;

    // Robustness knobs:
    private readonly int _connectTimeoutMs = 1500;
    private readonly int _readTimeoutMs = 1200;
    private readonly int _offlineAfterFailures = 3;
    private readonly int _reconnectDelayMs = 800;

    private CancellationTokenSource? _cts;

    // Keep current socket so Stop() can break a hanging read/connect
    private TcpClient? _tcp;
    private readonly object _tcpLock = new();

    public event Action<bool>? CoilValueReceived;
    public event Action<bool>? ConnectionStateChanged;

    public ModbusMonitor(string ip, int port, ushort coilAddress, int pollMs)
    {
        _ip = ip;
        _port = port;
        _coilAddress = coilAddress;
        _pollMs = pollMs;
    }

    public void Start()
    {
        if (_cts != null) return;
        _cts = new CancellationTokenSource();
        Task.Run(() => LoopAsync(_cts.Token));
    }

    public void Stop()
    {
        try { _cts?.Cancel(); } catch { }

        // Force-break any hanging socket operations immediately
        try
        {
            lock (_tcpLock)
            {
                _tcp?.Close();
                _tcp?.Dispose();
                _tcp = null;
            }
        }
        catch { }

        _cts = null;
    }

    private async Task LoopAsync(CancellationToken ct)
    {
        bool? online = null;
        SetOnline(ref online, false); // announce OFFLINE immediately at start

        int failures = 0;

        while (!ct.IsCancellationRequested)
        {
            TcpClient? tcp = null;

            try
            {
                tcp = new TcpClient();

                lock (_tcpLock)
                    _tcp = tcp;

                // Connect with timeout
                await WithTimeout(tcp.ConnectAsync(_ip, _port), _connectTimeoutMs, ct);

                // Socket timeouts (helps some blocking operations)
                tcp.ReceiveTimeout = _readTimeoutMs;
                tcp.SendTimeout = _readTimeoutMs;
                tcp.NoDelay = true;

                var factory = new ModbusFactory();
                var master = factory.CreateMaster(tcp);

                // connected -> online
                failures = 0;
                SetOnline(ref online, true);

                // Poll loop (do NOT trust tcp.Connected for link state)
                while (!ct.IsCancellationRequested)
                {
                    bool coilValue = await ReadSingleCoilWithTimeout(master, _coilAddress, _readTimeoutMs, ct);

                    // success
                    failures = 0;
                    CoilValueReceived?.Invoke(coilValue);

                    await Task.Delay(_pollMs, ct);
                }
            }
            catch (OperationCanceledException)
            {
                // stopping
                break;
            }
            catch
            {
                failures++;

                if (failures >= _offlineAfterFailures)
                    SetOnline(ref online, false);

                // Ensure socket is dropped so next loop truly reconnects
                try
                {
                    lock (_tcpLock)
                    {
                        _tcp?.Close();
                        _tcp?.Dispose();
                        _tcp = null;
                    }
                }
                catch { }

                // backoff before reconnect
                try { await Task.Delay(_reconnectDelayMs, ct); } catch { }
            }
            finally
            {
                try
                {
                    if (tcp != null)
                    {
                        tcp.Close();
                        tcp.Dispose();
                    }
                }
                catch { }

                lock (_tcpLock)
                {
                    if (ReferenceEquals(_tcp, tcp))
                        _tcp = null;
                }
            }
        }

        // Ensure we end offline when loop exits
        SetOnline(ref online, false);
    }

    private static async Task<bool> ReadSingleCoilWithTimeout(IModbusMaster master, ushort coilAddress, int timeoutMs, CancellationToken ct)
    {
        // NModbus reads blocks; we read 1 coil
        // UnitId (slaveAddress) for Modbus TCP is often ignored but required by API
        const byte unitId = 1;

        var readTask = master.ReadCoilsAsync(unitId, coilAddress, 1);
        var coils = await WithTimeout(readTask, timeoutMs, ct);
        return coils.Length > 0 && coils[0];
    }

    private static async Task<T> WithTimeout<T>(Task<T> task, int timeoutMs, CancellationToken ct)
    {
        var timeoutTask = Task.Delay(timeoutMs, ct);
        var completed = await Task.WhenAny(task, timeoutTask).ConfigureAwait(false);

        if (completed == timeoutTask)
            throw new TimeoutException($"Operation timed out after {timeoutMs} ms.");

        // Propagate exceptions from the original task
        return await task.ConfigureAwait(false);
    }

    private static async Task WithTimeout(Task task, int timeoutMs, CancellationToken ct)
    {
        var timeoutTask = Task.Delay(timeoutMs, ct);
        var completed = await Task.WhenAny(task, timeoutTask).ConfigureAwait(false);

        if (completed == timeoutTask)
            throw new TimeoutException($"Operation timed out after {timeoutMs} ms.");

        await task.ConfigureAwait(false);
    }

    private void SetOnline(ref bool? state, bool newState)
    {
        if (state.HasValue && state.Value == newState) return;
        state = newState;
        ConnectionStateChanged?.Invoke(newState);
    }
}
