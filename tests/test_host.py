#!/usr/bin/python2

from hosttest import *
import hosttest
import signal
import struct
import time

def setup_function(function):
    reset()
    connect_socket()

def teardown_function(function):
    kill_host()
    kill_jack()
    reset_socket()

def test_reconnect_after_reset_during_reply():
    command = "feature_enable processing 0"
    assert s(command) == ["0"]

    # Hold the reply until the client has reset the connection.
    pid = hosttest.host.pid
    os.kill(pid, signal.SIGSTOP)
    try:
        os.waitpid(pid, os.WUNTRACED)
        with hosttest.sock as client:
            client.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
            client.sendall((command + "\0").encode())
    finally:
        os.kill(pid, signal.SIGCONT)

    reset_socket()
    connect_socket()
    assert s(command) == ["0"]

def test_load_gain_change_param():
    r = load_egamp()
    assert int(r[0]) == 0
    r = s("param_get 0 gain")
    assert int(r[0]) == 0
    assert float(r[1]) == 0.0
    r = s("param_set 0 gain 5.0")
    assert int(r[0]) == 0
    r = s("param_get 0 gain")
    assert int(r[0]) == 0
    assert float(r[1]) == 5.0
    r = s("remove 0")
    assert int(r[0]) == 0

def test_preset_load():
    r = load_egamp()
    assert int(r[0]) == 0
    r = s('preset_load 0 urn:test:Gain3')
    assert int(r[0]) == 0
    r = s("param_get 0 gain")
    assert int(r[0]) == 0
    assert float(r[1]) == 3.0

def test_preset_save():
    r = load_egamp()
    assert int(r[0]) == 0
    r = s('param_set 0 gain 5.0')
    assert int(r[0]) == 0

    r = s("preset_save 0 Gain5 /tmp/lv2path/presets.lv2 gain_5.ttl")
    assert int(r[0]) == 0

    # restarting the mod-host to load the saved preset
    kill_host()
    run_host()
    reset_socket()
    time.sleep(.3)
    connect_socket()

    load_egamp()
    r = s('param_get 0 gain')
    assert int(r[0]) == 0
    assert float(r[1]) == 0.0

    r = s('preset_load 0 file:///tmp/lv2path/presets.lv2/gain_5.ttl')
    assert int(r[0]) == 0

    r = s('param_get 0 gain')
    assert int(r[0]) == 0
    assert float(r[1]) == 5.0

def test_state_is_saved_and_reported_while_bypassed():
    bundle = "/tmp/lv2path/worker-state.lv2"
    shutil.copytree("tests/worker-state.lv2", bundle)
    subprocess.check_call(["cc", "-shared", "-fPIC", "-o", bundle + "/worker-state.so", bundle + "/worker-state.c"])
    os.makedirs("/tmp/lv2path/before/effect-0")
    with open("/tmp/lv2path/before/effect-0/effect.ttl", "w") as f:
        f.write("""@prefix lv2: <http://lv2plug.in/ns/lv2core#> .
@prefix pset: <http://lv2plug.in/ns/ext/presets#> .
@prefix state: <http://lv2plug.in/ns/ext/state#> .
<> a pset:Preset ; lv2:appliesTo <urn:test:worker-state> ;
    state:state [ <urn:test:worker-state#value> 42 ] .
""")

    # restarting the mod-host to find the plugin
    kill_host()
    run_host("-f", "5556")
    reset_socket()
    time.sleep(.5)
    connect_socket()
    feedback = socket.create_connection(("localhost", 5556))
    feedback.settimeout(1)

    assert int(s("add urn:test:worker-state 0")[0]) == 0
    assert int(s("bypass 0 1")[0]) == 0
    assert int(s("state_load /tmp/lv2path/before")[0]) == 0
    time.sleep(.3)
    assert int(s("state_save /tmp/lv2path/after")[0]) == 0

    with open("/tmp/lv2path/after/effect-0/effect.ttl") as f:
        assert "urn:test:worker-state#value" in f.read()
    assert b"patch_set 0 urn:test:worker-state#value i 42" in feedback.recv(4096)
    feedback.close()
