#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TechniSat recordings copier / TechniSat Aufnahmen-Kopierer (unofficial)
======================================================================

EN: Lists the recordings of a TechniSat DIGIT ISIO STC+ (and similar receivers
    with a USB hard disk) over the network, copies the selected recordings to
    the PC together with their extra files (DESC, MKS) into one folder per
    recording, and can delete recordings on the receiver. The user interface
    is available in English and German.

DE: Zeigt die Aufnahmen eines TechniSat DIGIT ISIO STC+ (und aehnlicher
    Receiver mit USB-Festplatte) im Netzwerk an, kopiert sie samt Zusatzdateien
    (DESC, MKS) unveraendert in einen eigenen Ordner je Aufnahme und kann
    Aufnahmen auf dem Receiver loeschen. Die Oberflaeche gibt
    es auf Deutsch und Englisch.

Start (GUI):      python Receiver-Media-Manager.pyw
List only:        python Receiver-Media-Manager.pyw --list --ip 192.168.1.50
Copy a recording: python Receiver-Media-Manager.pyw --copy 40 --target D:\\Recordings
Delete:           python Receiver-Media-Manager.pyw --delete 40
Language:         add --lang en  or  --lang de

Requires only Python 3.9+ with tkinter (included in the standard Windows
installer). Errors are logged to a .log file named like this script, next to it.

The protocol was reverse-engineered from a network capture of Mediaport 1.3.9
talking to the user's own receiver; there is no official documentation. Please
spot-check copies of important recordings. Not affiliated with TechniSat.

License: PolyForm Noncommercial License 1.0.0 (see file LICENSE).
Required Notice: Copyright (c) 2026 Blade-1981 (https://github.com/Blade-1981)
"""

import argparse
import json
import logging
import os
import queue
import re
import socket
import struct
import sys
import threading
import time
import traceback
from datetime import datetime, timedelta

# --------------------------------------------------------------------------
# Settings - adjust here if needed / Einstellungen
# --------------------------------------------------------------------------
DEFAULT_IP = ""                        # IP address of the receiver; empty = enter it in the program once
DEFAULT_TARGET = os.path.join(os.path.expanduser("~"), "Videos", "Receiver-Media-Manager Recordings")   # default target folder
PORT = 2376
RECORDINGS_DIR = "recordings"          # folder name on the receiver's hard disk

# Folder name per recording, e.g. "Example Title 03.10.2025 19_12_00"
FOLDER_NAME = "{title} {date} {time}"
# File names inside that folder; {ext} comes from EXTENSIONS
FILE_NAME = "{title}.{ext}"
EXTENSIONS = {"TS": "ts", "DESC": "DESC", "MKS": "MKS"}
# Colour scheme: "auto" (like Windows), "hell" (light) or "dunkel" (dark).
# Can also be switched in the program.
THEME = "auto"
# Interface language: "auto" (like Windows), "de" or "en". Can also be switched in the program.
LANGUAGE = "auto"

# Characters Windows does not allow in file and folder names
INVALID_CHARS = r'[<>:"/\\|?*\x00-\x1f]'
INVALID_REPLACEMENT = "_"
MAX_NAME_LENGTH = 150

KEEPALIVE_SECONDS = 1.0                # Mediaport sends a keep-alive about every second
EPOCH = datetime(2000, 1, 1)           # time field: local seconds since 2000-01-01

CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".Receiver-Media-Manager.json")
def _log_path():
    """Log file next to the script; if that folder is not writable
    (e.g. under C:\\Program Files), in the user's home folder instead."""
    # log name follows the script name (Receiver-Media-Manager.pyw -> Receiver-Media-Manager.log)
    name = os.path.splitext(os.path.basename(os.path.abspath(__file__)))[0] + ".log"
    folder = os.path.dirname(os.path.abspath(__file__))
    if not os.access(folder, os.W_OK):
        folder = os.path.expanduser("~")
    return os.path.join(folder, name)


LOG_PATH = _log_path()

log = logging.getLogger("technisat")


# --------------------------------------------------------------------------
# Languages / Sprachen
# --------------------------------------------------------------------------
STRINGS = {
    "de": {
        # window and header
        "app_title": "TechniSat Aufnahmen",
        "header_title": "Aufnahmen",
        "not_connected": "Nicht verbunden",
        "disconnected": "Getrennt",
        "device_info": "%s · %s",
        "recorder_ip": "Recorder-IP",
        "btn_connect": "Verbinden",
        "btn_connected": "Verbunden",
        "btn_connecting": "Verbinde …",
        "conn_unreachable": "Receiver nicht erreichbar. Ist er eingeschaltet und stimmt die IP-Adresse? Läuft Mediaport noch oder ist ein anderes Programm verbunden?",
        "btn_theme": "Hell / Dunkel",
        "lang_switch": "English",
        "filter_label": "Suchen",
        "col_title": "Titel",
        "col_when": "Aufgenommen",
        "col_size": "Größe",
        "col_id": "ID",
        "count": "%d von %d Aufnahmen",
        "target_label": "Zielordner",
        "btn_pick": "Ändern…",
        "skip_label": "Bereits kopierte überspringen",
        "sel_none": "Nichts ausgewählt",
        "sel_some": "%d ausgewählt · %s",
        "btn_copy": "Kopieren",
        "btn_delete": "Löschen",
        "btn_cancel": "Abbrechen",
        "datefmt": "%d.%m.%Y %H:%M",
        # status line
        "status_idle": "Bitte „Verbinden“ drücken.",
        "connecting": "Verbinde mit %s …",
        "loaded": "%d Aufnahmen geladen.",
        "error": "Fehler: %s",
        "cancelling": "Breche ab …",
        "reconnecting": "Verbinde neu …",
        "deleting": "(%d/%d) Lösche %s …",
        "done": "Fertig.",
        "nothing_copied": "Nichts kopiert.",
        "progress_text": "%s: %s von %s (%.0f %%, %s/s)",
        # dialogs
        "ip_missing_title": "IP fehlt",
        "ip_missing_msg": "Bitte die IP-Adresse des Recorders eintragen.",
        "conn_failed_title": "Verbindung fehlgeschlagen",
        "conn_failed_msg": "%s\n\nProtokoll: %s",
        "nothing_selected_title": "Nichts ausgewählt",
        "nothing_selected_copy": "Bitte zuerst eine oder mehrere Aufnahmen markieren.",
        "nothing_selected_delete": "Bitte zuerst die zu löschenden Aufnahmen markieren.",
        "target_missing_title": "Zielordner fehlt",
        "target_missing_msg": "Bitte einen Zielordner angeben.",
        "target_error_title": "Zielordner",
        "target_error_msg": "Der Zielordner kann nicht angelegt werden:\n%s",
        "space_title": "Zu wenig Platz?",
        "space_msg": "Benötigt: %s, frei: %s.\nTrotzdem versuchen?",
        "need_connect_title": "Nicht verbunden",
        "need_connect_msg": "Bitte zuerst verbinden.",
        "not_in_list": "Aufnahme nicht mehr in der Liste – bitte aktualisieren",
        "result_title": "Ergebnis",
        "res_ok": "kopiert",
        "res_skipped": "bereits vorhanden, übersprungen",
        "res_size_diff": "kopiert, aber Größe weicht ab (bitte prüfen)",
        "res_cancelled": "abgebrochen",
        "res_deleted": "gelöscht",
        "connection": "Verbindung",
        "delete_title": "Löschen bestätigen",
        "delete_header": "Diese Aufnahmen werden auf dem Recorder UNWIDERRUFLICH gelöscht:\n\n",
        "and_more": "… und %d weitere",
        "delete_nocopy": "\n\nACHTUNG: Für %d dieser Aufnahmen wurde im Zielordner keine vollständige Kopie gefunden:\n",
        "delete_really": "\n\nWirklich löschen?",
        "nocopy_title": "Ohne Kopie löschen?",
        "nocopy_msg": "Für %d Aufnahme(n) gibt es keine geprüfte Kopie. Sie sind danach endgültig weg.\n\nTrotzdem löschen?",
        # errors
        "err_timeout": "Keine Antwort. Läuft Mediaport noch oder ist ein anderes Programm verbunden?",
        "err_closed": "Der Recorder hat die Verbindung geschlossen",
        "err_unexpected": "Unerwartete Antwort bei '%s': %s statt %s",
        "what_drives": "Laufwerksabfrage",
        "what_dir": "Verzeichnisabfrage",
        "what_path": "Pfad %s",
        "err_no_drive": "Der Recorder meldet keine Festplatte",
        "err_no_recdir": "Kein Ordner '%s' gefunden (Laufwerke: %s)",
        "err_bad_entry": "Unerwarteter Listeneintrag: %s",
        "err_delete_ambiguous": "Die Aufnahme '%s' ist in der aktuellen Liste nicht eindeutig vorhanden – bitte Liste aktualisieren",
        "err_delete_failed": "Der Recorder hat das Löschen nicht bestätigt (Antwort %s)",
        "err_rejected": "Der Recorder lehnt die Aufnahme ab (Antwort %s)",
        "err_bad_block": "Unerwarteter Blockkopf: %s",
        "err_transfer_timeout": "Zeitüberschreitung während der Übertragung",
        "err_transfer_closed": "Verbindung während der Übertragung beendet",
        # info file
        # command line
        "cli_no_ip": "Keine IP-Adresse angegeben: --ip verwenden oder einmal in der Oberfläche verbinden.",
        "cli_connected": "Verbunden mit: %s (%s)",
        "cli_no_id": "Keine Aufnahme mit der ID %s gefunden.",
        "cli_to_delete": "Zu löschen: %s (%s, %s)",
        "cli_confirm": "Wirklich unwiderruflich löschen? (ja/nein) ",
        "cli_cancelled": "Abgebrochen.",
        "cli_deleted": "Gelöscht.",
    },
    "en": {
        "app_title": "TechniSat Recordings",
        "header_title": "Recordings",
        "not_connected": "Not connected",
        "disconnected": "Disconnected",
        "device_info": "%s · %s",
        "recorder_ip": "Recorder IP",
        "btn_connect": "Connect",
        "btn_connected": "Connected",
        "btn_connecting": "Connecting …",
        "conn_unreachable": "Receiver not reachable. Is it switched on and is the IP address correct? Is Mediaport still running, or another program connected?",
        "btn_theme": "Light / Dark",
        "lang_switch": "Deutsch",
        "filter_label": "Search",
        "col_title": "Title",
        "col_when": "Recorded",
        "col_size": "Size",
        "col_id": "ID",
        "count": "%d of %d recordings",
        "target_label": "Target folder",
        "btn_pick": "Change…",
        "skip_label": "Skip already copied",
        "sel_none": "Nothing selected",
        "sel_some": "%d selected · %s",
        "btn_copy": "Copy",
        "btn_delete": "Delete",
        "btn_cancel": "Cancel",
        "datefmt": "%Y-%m-%d %H:%M",
        "status_idle": "Press “Connect” to start.",
        "connecting": "Connecting to %s …",
        "loaded": "%d recordings loaded.",
        "error": "Error: %s",
        "cancelling": "Cancelling …",
        "reconnecting": "Reconnecting …",
        "deleting": "(%d/%d) Deleting %s …",
        "done": "Done.",
        "nothing_copied": "Nothing copied.",
        "progress_text": "%s: %s of %s (%.0f %%, %s/s)",
        "ip_missing_title": "IP address missing",
        "ip_missing_msg": "Please enter the IP address of the recorder.",
        "conn_failed_title": "Connection failed",
        "conn_failed_msg": "%s\n\nLog: %s",
        "nothing_selected_title": "Nothing selected",
        "nothing_selected_copy": "Please select one or more recordings first.",
        "nothing_selected_delete": "Please select the recordings to delete first.",
        "target_missing_title": "Target folder missing",
        "target_missing_msg": "Please enter a target folder.",
        "target_error_title": "Target folder",
        "target_error_msg": "The target folder cannot be created:\n%s",
        "space_title": "Not enough space?",
        "space_msg": "Required: %s, free: %s.\nTry anyway?",
        "need_connect_title": "Not connected",
        "need_connect_msg": "Please connect first.",
        "not_in_list": "Recording is no longer in the list – please refresh",
        "result_title": "Result",
        "res_ok": "copied",
        "res_skipped": "already present, skipped",
        "res_size_diff": "copied, but the size differs (please check)",
        "res_cancelled": "cancelled",
        "res_deleted": "deleted",
        "connection": "Connection",
        "delete_title": "Confirm deletion",
        "delete_header": "These recordings will be PERMANENTLY deleted from the recorder:\n\n",
        "and_more": "… and %d more",
        "delete_nocopy": "\n\nWARNING: No complete copy was found in the target folder for %d of these recordings:\n",
        "delete_really": "\n\nReally delete?",
        "nocopy_title": "Delete without a copy?",
        "nocopy_msg": "There is no verified copy of %d recording(s). They will be gone for good.\n\nDelete anyway?",
        "err_timeout": "No response. Is Mediaport still running or another program connected?",
        "err_closed": "The recorder closed the connection",
        "err_unexpected": "Unexpected answer to '%s': %s instead of %s",
        "what_drives": "drive query",
        "what_dir": "directory query",
        "what_path": "path %s",
        "err_no_drive": "The recorder reports no hard disk",
        "err_no_recdir": "No folder '%s' found (drives: %s)",
        "err_bad_entry": "Unexpected list entry: %s",
        "err_delete_ambiguous": "The recording '%s' is not uniquely present in the current list – please refresh the list",
        "err_delete_failed": "The recorder did not confirm the deletion (answer %s)",
        "err_rejected": "The recorder rejects the recording (answer %s)",
        "err_bad_block": "Unexpected block header: %s",
        "err_transfer_timeout": "Timed out during the transfer",
        "err_transfer_closed": "Connection ended during the transfer",
        "cli_no_ip": "No IP address given: use --ip, or connect once in the graphical interface.",
        "cli_connected": "Connected to: %s (%s)",
        "cli_no_id": "No recording with ID %s found.",
        "cli_to_delete": "To delete: %s (%s, %s)",
        "cli_confirm": "Really delete permanently? (yes/no) ",
        "cli_cancelled": "Cancelled.",
        "cli_deleted": "Deleted.",
    },
}

_language = "de"


def set_language(code):
    global _language
    _language = code if code in STRINGS else "en"


def get_language():
    return _language


class TrKey(str):
    """Marks an argument as a string key that is translated when the text is built,
    so a message that is already on screen follows a later language switch."""


def tr(key, *args):
    text = STRINGS[_language].get(key) or STRINGS["en"].get(key) or key
    args = tuple(tr(a) if isinstance(a, TrKey) else a for a in args)
    return text % args if args else text


def detect_language():
    """German if the Windows display language (or locale) is German, otherwise English."""
    try:
        import ctypes
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return "de" if (langid & 0x3FF) == 0x07 else "en"
    except Exception:
        pass
    try:
        import locale
        loc = locale.getlocale()[0] or os.environ.get("LANG", "")
        return "de" if loc.lower().startswith("de") else "en"
    except Exception:
        return "en"



def setup_logging():
    """Log to a file that stays small: at most about 1 MB plus two older copies."""
    try:
        from logging.handlers import RotatingFileHandler
        handler = RotatingFileHandler(LOG_PATH, maxBytes=512 * 1024, backupCount=2, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logging.basicConfig(level=logging.DEBUG, handlers=[handler])
    except Exception:  # no write permission at all
        logging.basicConfig(level=logging.WARNING)


# --------------------------------------------------------------------------
# Hilfsfunktionen
# --------------------------------------------------------------------------
class ProtocolError(Exception):
    pass


class ProtocolTimeout(ProtocolError):
    pass


class Cancelled(Exception):
    pass


def safe_name(text):
    text = re.sub(INVALID_CHARS, INVALID_REPLACEMENT, text)
    text = text.strip().rstrip(". ")
    return text or "Recording"


def human_size(n):
    mb = n / (1024 * 1024)
    if mb >= 1024:
        text = "%.2f GB" % (mb / 1024)
    else:
        text = ("%.0f MB" % mb) if mb >= 10 else ("%.1f MB" % mb)
    return text.replace(".", ",") if get_language() == "de" else text


# --------------------------------------------------------------------------
class Recording:
    def __init__(self, rec_id, title, size, stamp):
        self.id = rec_id
        self.title = title
        self.size = size           # Film + MKS, in Bytes
        self.stamp = stamp         # Rohwert des Zeitfelds
        try:
            self.when = EPOCH + timedelta(seconds=stamp)
        except OverflowError:
            self.when = EPOCH

    @property
    def key(self):
        return (self.title, self.stamp, self.size)

    def folder_name(self):
        name = FOLDER_NAME.format(
            date=self.when.strftime("%d.%m.%Y"),
            time=self.when.strftime("%H_%M_%S"),
            title=self.title,
        )
        return safe_name(name)[:MAX_NAME_LENGTH].rstrip(". ")

    def file_base(self):
        return safe_name(self.title)[:MAX_NAME_LENGTH].rstrip(". ")


def copy_is_complete(rec, dest_root):
    """True if the target folder contains the film and/or MKS file and together they
    match exactly the size reported by the recorder."""
    folder = os.path.join(dest_root, rec.folder_name())
    base = rec.file_base()
    total, found = 0, 0
    for key in ("TS", "MKS"):
        path = os.path.join(folder, FILE_NAME.format(title=base, ext=EXTENSIONS[key]))
        try:
            total += os.path.getsize(path)
            found += 1
        except OSError:
            pass
    return found > 0 and total == rec.size


# --------------------------------------------------------------------------
# Protokoll
# --------------------------------------------------------------------------
class Recorder:
    """Small client for the TCP protocol on port 2376."""

    def __init__(self, ip, port=PORT, timeout=10):
        self.ip = ip
        self.port = port
        self.timeout = timeout
        self.sock = None
        self.lock = threading.Lock()
        self.device_name = ""
        self.drive_path = None
        self.drive_label = ""
        self.recordings = []
        self._connect_deadline = None

    def _remaining_connect_time(self):
        if self._connect_deadline is None:
            return self.timeout
        remaining = self._connect_deadline - time.monotonic()
        if remaining <= 0:
            raise ProtocolTimeout(tr("err_timeout"))
        return remaining

    def _set_socket_timeout(self, maximum=None):
        if self.sock is not None:
            remaining = self._remaining_connect_time()
            self.sock.settimeout(min(remaining, maximum) if maximum is not None else remaining)

    # -- Grundfunktionen ---------------------------------------------------
    def connected(self):
        return self.sock is not None

    def close(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None

    def _read(self, n):
        buf = bytearray()
        while len(buf) < n:
            try:
                self._set_socket_timeout()
                part = self.sock.recv(n - len(buf))
            except socket.timeout:
                raise ProtocolTimeout(tr("err_timeout"))
            if not part:
                raise ProtocolError(tr("err_closed"))
            buf += part
        return bytes(buf)

    def _read_str(self):
        n = self._read(1)[0]
        return self._read(n).decode("utf-8", "replace")

    def _send(self, data):
        log.debug("C>S %s", data[:40].hex(" "))
        self._set_socket_timeout()
        self.sock.sendall(data)

    def _drain(self, wait=0.3):
        """Vorhandene, unerwartete Restbytes verwerfen."""
        try:
            self._set_socket_timeout(wait)
            while True:
                part = self.sock.recv(65536)
                if not part:
                    break
                log.debug("verworfen: %s", part[:40].hex(" "))
        except (socket.timeout, OSError):
            pass
        finally:
            if self.sock:
                self._set_socket_timeout()

    # -- connection and directories ---------------------------------------
    def connect(self):
        """Connect and start the session the way Mediaport does.

        The first attempt waits about as long as Mediaport (roughly 1.5 s between
        the greeting and the first command). If that fails, a second attempt
        waits longer.
        """
        last_error = None
        self._connect_deadline = time.monotonic() + self.timeout
        try:
            for attempt, idle in enumerate((1.3, 4.5), 1):
                self._remaining_connect_time()
                try:
                    self._open(idle)
                    self._remaining_connect_time()
                    return
                except (ProtocolError, OSError) as exc:
                    last_error = exc
                    log.warning("Verbindungsversuch %d fehlgeschlagen: %s", attempt, exc)
                    self.close()
                    remaining = self._remaining_connect_time()
                    time.sleep(min(1.0, remaining))
            self._remaining_connect_time()
            raise last_error
        finally:
            self._connect_deadline = None

    def _open(self, idle):
        self.close()
        log.info("Verbinde mit %s:%s (Wartezeit %.1f s)", self.ip, self.port, idle)
        connect_timeout = self._remaining_connect_time()
        s = socket.create_connection((self.ip, self.port), timeout=connect_timeout)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock = s
        self._set_socket_timeout()
        # Mediaport starts every connection with a keep-alive (01 -> 01)
        # and only then asks for the device name (02).
        self._send(b"\x01")
        first = self._read(1)
        log.debug("S>C %s", first.hex())
        time.sleep(0.05)
        self._send(b"\x02")
        head = self._read(9)
        name = self._read(head[8])
        self.device_name = name.decode("utf-8", "replace")
        log.info("Geraet: %s", self.device_name)
        # Afterwards Mediaport sends several keep-alives and waits about 1.5 s
        # before the first command.
        self._send(b"\x01")           # the recorder does not answer this one
        end = time.monotonic() + min(idle, self._remaining_connect_time())
        time.sleep(min(0.1, self._remaining_connect_time()))
        while True:
            self._drain(0.05)
            self._keepalive_soft()
            if time.monotonic() + 1.1 >= end:
                break
            time.sleep(min(1.1, self._remaining_connect_time()))
        remaining_idle = end - time.monotonic()
        if remaining_idle > 0:
            time.sleep(min(remaining_idle, self._remaining_connect_time()))
        self._drain(0.05)
        self._find_drive()

    def _keepalive_soft(self):
        """Send a keep-alive; a missing answer is not a problem here."""
        self._send(b"\x01")
        self._set_socket_timeout(1.0)
        try:
            reply = self.sock.recv(1)
            if not reply:
                raise ProtocolError(tr("err_closed"))
            log.debug("S>C %s", reply.hex())
        except socket.timeout:
            log.debug("keine Antwort auf Lebenszeichen")
        finally:
            if self.sock:
                self._set_socket_timeout()

    def _expect(self, expected, what):
        got = self._read(1)
        log.debug("S>C %s (%s)", got.hex(), what)
        if got != expected:
            raise ProtocolError(tr("err_unexpected", what, got.hex(), expected.hex()))

    def _get_drives(self):
        self._drain(0.05)
        self._send(b"\x03\x00\x00")
        self._expect(b"\x01", tr("what_drives"))
        count = struct.unpack(">H", self._read(2))[0]
        drives = []
        for _ in range(count):
            self._read(2)  # Typ/Kennzeichen, Bedeutung unbekannt
            name = self._read_str()
            path = self._read_str()
            drives.append((name, path))
        log.info("Laufwerke: %s", drives)
        return drives

    def _list_dir(self, parts):
        """Query a directory. The recorder acknowledges every partial message with 01,
        the last path part with F9; the answer follows afterwards."""
        self._drain(0.05)
        self._send(b"\x03\x00" + bytes([len(parts)]))
        self._expect(b"\x01", tr("what_dir"))
        for i, part in enumerate(parts):
            time.sleep(0.03)  # every path part is sent separately, like Mediaport does
            self._send(part.encode("utf-8"))
            last = i == len(parts) - 1
            self._expect(b"\xf9" if last else b"\x01", tr("what_path", part))
        # After the F9 acknowledgement Mediaport immediately sends a keep-alive (01);
        # only then does the recorder deliver the answer. The reply to this
        # keep-alive (01) comes before the actual data.
        self._send(b"\x01")
        first = self._read(1)
        if first == b"\x01":
            head = self._read(2)
        else:
            head = first + self._read(1)
        log.debug("S>C Anzahl %s", head.hex())
        count = struct.unpack(">H", head)[0]
        return count

    def _list_subdirs(self, path):
        count = self._list_dir([path])
        names = []
        for _ in range(count):
            self._read(2)
            names.append(self._read_str())
        return names

    def _find_drive(self):
        drives = self._get_drives()
        if not drives:
            raise ProtocolError(tr("err_no_drive"))
        for label, path in drives:
            names = self._list_subdirs(path)
            log.info("Inhalt von %s: %s", path, names)
            if RECORDINGS_DIR in names:
                self.drive_label, self.drive_path = label, path
                return
        raise ProtocolError(tr("err_no_recdir", RECORDINGS_DIR, drives))

    # -- Aufnahmenliste -------------------------------------------------------
    def list_recordings(self):
        count = self._list_dir([self.drive_path, RECORDINGS_DIR])
        items = []
        for _ in range(count):
            marker = self._read(1)
            if marker != b"\x07":
                raise ProtocolError(tr("err_bad_entry", marker.hex()))
            rec_id = struct.unpack(">H", self._read(2))[0]
            title = self._read_str()
            size = struct.unpack(">Q", self._read(8))[0]
            stamp = struct.unpack(">I", self._read(4))[0]
            items.append(Recording(rec_id, title, size, stamp))
        self._drain()
        self.recordings = items
        log.info("%d Aufnahmen gelesen", len(items))
        return items

    def keepalive(self):
        self.sock.settimeout(3)
        try:
            self._send(b"\x01")
            reply = self._read(1)
            if reply != b"\x01":
                log.debug("ungewoehnliche Antwort auf Lebenszeichen: %s", reply.hex())
        finally:
            if self.sock:
                self.sock.settimeout(self.timeout)

    # -- Loeschen -------------------------------------------------------------
    def delete_recording(self, rec):
        """Deletes a recording on the recorder (IRREVERSIBLE).

        The recorder reuses IDs. Therefore the list is re-read immediately before
        deleting and the recording is looked up by title, time and size - never
        by the ID from an older list alone.
        """
        fresh = self.list_recordings()
        match = [r for r in fresh if r.key == rec.key]
        if len(match) != 1:
            raise ProtocolError(tr("err_delete_ambiguous", rec.title))
        current = match[0]
        log.warning("LOESCHE ID %s '%s' (%s Bytes)", current.id, current.title, current.size)
        self._drain(0.05)
        self._send(b"\x17" + struct.pack(">H", current.id))
        self.sock.settimeout(60)
        try:
            answer = self._read(1)
        finally:
            if self.sock:
                self.sock.settimeout(self.timeout)
        if answer != b"\x01":
            raise ProtocolError(tr("err_delete_failed", answer.hex()))
        log.info("Geloescht: ID %s", current.id)

    # -- Kopieren -------------------------------------------------------------
    def copy_recording(self, rec, dest_root, progress=None, cancel=None, skip_existing=True):
        """Copy recording files (including DESC) unchanged into dest_root/<folder>/."""
        folder = os.path.join(dest_root, rec.folder_name())
        base = rec.file_base()
        ts_final = os.path.join(folder, FILE_NAME.format(title=base, ext=EXTENSIONS["TS"]))
        if skip_existing and os.path.isfile(ts_final) and os.path.getsize(ts_final) > 0:
            return "skipped", folder
        os.makedirs(folder, exist_ok=True)

        self._drain(0.05)
        self._send(b"\x05" + struct.pack(">H", rec.id) + b"\x00" * 8)
        status = self._read(1)
        if status != b"\x01":
            raise ProtocolError(tr("err_rejected", status.hex()))
        total = struct.unpack(">Q", self._read(8))[0]
        n_files = self._read(1)[0]
        names = {}
        for _ in range(n_files):
            idx = self._read(1)[0]
            names[idx] = self._read_str()
        log.info("Kopiere ID %s '%s': %s Bytes, Dateien %s", rec.id, rec.title, total, names)
        # Like Mediaport: a keep-alive right after the answer header, then the data follows
        self._send(b"\x01")

        handles, paths = {}, {}
        counted = 0
        last_report = 0.0
        ok = False
        try:
            while True:
                if cancel is not None and cancel.is_set():
                    raise Cancelled()
                first = self._read(1)
                if first == b"\xff":
                    break
                header = first + self._read(7)
                idx = header[0]
                length = struct.unpack(">I", header[1:5])[0]
                if header[5:8] != b"***" or length > 64 * 1024 * 1024:
                    raise ProtocolError(tr("err_bad_block", header.hex(" ")))
                if idx not in handles:
                    ext = EXTENSIONS.get(names.get(idx, ""), names.get(idx, str(idx)).lower())
                    final = os.path.join(folder, FILE_NAME.format(title=base, ext=ext))
                    paths[idx] = final
                    handles[idx] = open(final + ".part", "wb")
                remaining = length
                while remaining:
                    if cancel is not None and cancel.is_set():
                        raise Cancelled()
                    try:
                        data = self.sock.recv(min(remaining, 1 << 20))
                    except socket.timeout:
                        raise ProtocolTimeout(tr("err_transfer_timeout"))
                    if not data:
                        raise ProtocolError(tr("err_transfer_closed"))
                    handles[idx].write(data)
                    remaining -= len(data)
                    if names.get(idx) in ("TS", "MKS"):
                        counted += len(data)
                    now = time.time()
                    if progress and now - last_report > 0.2:
                        progress(counted, total)
                        last_report = now
            ok = True
        finally:
            for h in handles.values():
                try:
                    h.close()
                except OSError:
                    pass
            if not ok:
                for final in paths.values():
                    try:
                        os.remove(final + ".part")
                    except OSError:
                        pass
                # after an abort the data stream is no longer usable
                self.close()

        for final in paths.values():
            if os.path.exists(final):
                os.remove(final)
            os.replace(final + ".part", final)
        if progress:
            progress(counted, total)
        self._drain()
        if counted != total:
            log.warning("Groesse weicht ab: erwartet %s, erhalten %s", total, counted)
            return "size_differs", folder
        return "ok", folder


# --------------------------------------------------------------------------
# Einstellungen speichern
# --------------------------------------------------------------------------
def load_config():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_config(cfg):
    try:
        data = load_config()
        data.update(cfg)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


# --------------------------------------------------------------------------
# Oberflaeche
# --------------------------------------------------------------------------
PALETTES = {
    "hell": dict(
        bg="#f1f3f7", surface="#ffffff", surface2="#f6f7fa", text="#1b1f27", muted="#6b7280",
        border="#dfe3ea", accent="#2563eb", accent_hover="#1d4ed8", accent_press="#1e40af",
        accent_text="#ffffff", danger="#dc2626", danger_hover="#b91c1c", danger_press="#991b1b",
        sel="#dbe7ff", sel_text="#1b1f27", zebra="#f8f9fc", ok="#16a34a", bad="#dc2626",
        btn="#e8ebf1", btn_hover="#dde1ea", btn_press="#d1d6e0", disabled_bg="#eceef2",
        disabled_fg="#a3a9b5", trough="#e3e6ec", thumb="#c3c8d2", thumb_hover="#a8aebb",
    ),
    "dunkel": dict(
        bg="#14171c", surface="#1c2027", surface2="#232831", text="#e6e8ee", muted="#8a93a3",
        border="#2f3541", accent="#3b82f6", accent_hover="#5b9bf8", accent_press="#2563eb",
        accent_text="#ffffff", danger="#dc3a3a", danger_hover="#ef4f4f", danger_press="#b91c1c",
        sel="#25406e", sel_text="#ffffff", zebra="#20252d", ok="#34d399", bad="#f87171",
        btn="#2a303b", btn_hover="#343b48", btn_press="#3e4756", disabled_bg="#22262e",
        disabled_fg="#5b6372", trough="#2a303b", thumb="#454d5c", thumb_hover="#5a6476",
    ),
}


def enable_dpi_awareness():
    """Crisp rendering on Windows screens with display scaling (125 %, 150 % ...)."""
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def system_prefers_dark():
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        )
        with key:
            return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
    except Exception:
        return False


def run_gui():
    enable_dpi_awareness()
    import tkinter as tk
    import tkinter.font as tkfont
    from tkinter import filedialog, messagebox, ttk

    class App(tk.Tk):
        def __init__(self):
            super().__init__()
            self.cfg = load_config()
            lang = self.cfg.get("lang") or LANGUAGE
            set_language(detect_language() if lang == "auto" else lang)
            self.title(tr("app_title"))
            try:  # window size follows the Windows display scaling (125 %, 150 % ...)
                self.scale = max(1.0, float(self.winfo_fpixels("1i")) / 96.0)
            except Exception:
                self.scale = 1.0
            self.geometry("%dx%d" % (1060 * self.scale, 740 * self.scale))
            self.minsize(int(880 * self.scale), int(600 * self.scale))
            self.client = None
            self.recordings = []
            self.busy = False
            self.connecting = False
            self.cancel = threading.Event()
            self.ui_queue = queue.Queue()
            self.sort_col = "when"
            self.sort_reverse = True
            self.row_to_rec = {}
            self.ka_misses = 0
            self._texts = []            # (widget, key) pairs that are re-translated on language change
            self._status = ("status_idle", ())
            self._device = ("not_connected", (), "idle")
            pref = self.cfg.get("theme") or THEME
            if pref not in PALETTES:
                pref = "dunkel" if system_prefers_dark() else "hell"
            self.theme = pref
            self._build()
            self._apply_theme()
            self._retranslate()
            self.after(100, self._pump)
            self.after(int(KEEPALIVE_SECONDS * 1000), self._keepalive_tick)
            if self.cfg.get("ip", "").strip():
                self.after(250, self._auto_connect)
            self.protocol("WM_DELETE_WINDOW", self._on_close)

        # -- construction --------------------------------------------------
        def _label(self, parent, key, **kw):
            w = ttk.Label(parent, text=tr(key), **kw)
            self._texts.append((w, key))
            return w

        def _button(self, parent, key, **kw):
            w = ttk.Button(parent, text=tr(key), **kw)
            self._texts.append((w, key))
            return w

        def _build(self):
            outer = ttk.Frame(self, padding=(24, 18, 24, 16))
            outer.pack(fill="both", expand=True)

            # header: title, connection status, IP and buttons
            header = ttk.Frame(outer)
            header.pack(fill="x")
            left = ttk.Frame(header)
            left.pack(side="left")
            self._label(left, "header_title", style="Title.TLabel").pack(anchor="w")
            sub = ttk.Frame(left)
            sub.pack(anchor="w", pady=(2, 0))
            self.device_dot = ttk.Label(sub, text="●", style="Idle.TLabel")
            self.device_dot.pack(side="left")
            self.device_var = tk.StringVar()
            ttk.Label(sub, textvariable=self.device_var, style="Muted.TLabel").pack(side="left", padx=(6, 0))

            right = ttk.Frame(header)
            right.pack(side="right")
            self.btn_lang = self._button(right, "lang_switch", style="Secondary.TButton",
                                         command=self.on_toggle_language)
            self.btn_lang.pack(side="right", padx=(8, 0))
            self.btn_theme = self._button(right, "btn_theme", style="Secondary.TButton",
                                          command=self.on_toggle_theme)
            self.btn_theme.pack(side="right", padx=(8, 0))
            self.btn_connect = self._button(right, "btn_connect", style="Accent.TButton", command=self.on_connect)
            self.btn_connect.pack(side="right", padx=(8, 0))
            self.ip_var = tk.StringVar(value=self.cfg.get("ip", DEFAULT_IP))
            ip_entry = ttk.Entry(right, textvariable=self.ip_var, width=16)
            ip_entry.pack(side="right")
            ip_entry.bind("<Return>", lambda e: self.on_connect())
            self._label(right, "recorder_ip", style="Muted.TLabel").pack(side="right", padx=(0, 8))

            # card with the recording list
            self.list_border = tk.Frame(outer, highlightthickness=0, bd=0)
            self.list_border.pack(fill="both", expand=True, pady=(16, 12))
            card = ttk.Frame(self.list_border, style="Card.TFrame")
            card.pack(fill="both", expand=True, padx=1, pady=1)

            bar = ttk.Frame(card, style="Card.TFrame", padding=(14, 12, 14, 10))
            bar.pack(fill="x")
            self._label(bar, "filter_label", style="CardMuted.TLabel").pack(side="left", padx=(0, 8))
            self.filter_var = tk.StringVar()
            self.filter_var.trace_add("write", lambda *a: self._fill_tree())
            ttk.Entry(bar, textvariable=self.filter_var, width=34).pack(side="left")
            self.count_var = tk.StringVar()
            ttk.Label(bar, textvariable=self.count_var, style="CardMuted.TLabel").pack(side="right")

            body = ttk.Frame(card, style="Card.TFrame")
            body.pack(fill="both", expand=True)
            cols = ("title", "when", "size", "id")
            self.tree = ttk.Treeview(body, columns=cols, show="headings", selectmode="extended")
            self.col_keys = {"title": "col_title", "when": "col_when", "size": "col_size", "id": "col_id"}
            widths = {"title": 540, "when": 170, "size": 110, "id": 60}
            for c in cols:
                anchor = "w" if c in ("title", "when") else "e"
                self.tree.heading(c, text=tr(self.col_keys[c]), anchor=anchor, command=lambda c=c: self._sort(c))
                self.tree.column(c, width=int(widths[c] * self.scale), anchor=anchor, stretch=(c == "title"))
            sb = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
            self.tree.configure(yscrollcommand=sb.set)
            self.tree.pack(side="left", fill="both", expand=True)
            sb.pack(side="left", fill="y")
            self.tree.bind("<<TreeviewSelect>>", lambda e: self._update_selection())
            self.tree.bind("<Control-a>", self._select_all)

            # card with target folder and actions
            self.action_border = tk.Frame(outer, highlightthickness=0, bd=0)
            self.action_border.pack(fill="x")
            act = ttk.Frame(self.action_border, style="Card.TFrame", padding=(16, 14))
            act.pack(fill="x", padx=1, pady=1)

            row1 = ttk.Frame(act, style="Card.TFrame")
            row1.pack(fill="x")
            self._label(row1, "target_label", style="CardMuted.TLabel", width=14).pack(side="left")
            self.target_var = tk.StringVar(value=self.cfg.get("target", DEFAULT_TARGET))
            ttk.Entry(row1, textvariable=self.target_var).pack(side="left", fill="x", expand=True)
            self._button(row1, "btn_pick", style="Secondary.TButton",
                         command=self.on_pick_target).pack(side="left", padx=(8, 0))

            row2 = ttk.Frame(act, style="Card.TFrame")
            row2.pack(fill="x", pady=(12, 0))
            self.skip_var = tk.BooleanVar(value=True)
            self.chk_skip = ttk.Checkbutton(row2, text=tr("skip_label"), variable=self.skip_var)
            self._texts.append((self.chk_skip, "skip_label"))
            self.chk_skip.pack(side="left")
            self.selection_var = tk.StringVar()
            ttk.Label(row2, textvariable=self.selection_var, style="CardMuted.TLabel").pack(side="right")

            ttk.Separator(act, orient="horizontal").pack(fill="x", pady=(14, 14))

            # button bar: the destructive action sits alone on the left,
            # the everyday actions (cancel / copy) on the right
            row3 = ttk.Frame(act, style="Card.TFrame")
            row3.pack(fill="x")
            self.btn_delete = self._button(row3, "btn_delete", style="Danger.TButton", command=self.on_delete)
            self.btn_delete.pack(side="left")
            self.btn_copy = self._button(row3, "btn_copy", style="Accent.TButton", command=self.on_copy)
            self.btn_copy.pack(side="right")
            self.btn_cancel = self._button(row3, "btn_cancel", style="Secondary.TButton",
                                           command=self.on_cancel, state="disabled")
            self.btn_cancel.pack(side="right", padx=(0, 8))

            # progress and status line
            self.progress = ttk.Progressbar(outer, maximum=100, style="Modern.Horizontal.TProgressbar")
            self.progress.pack(fill="x", pady=(14, 6))
            status_row = ttk.Frame(outer)
            status_row.pack(fill="x")
            self.status_var = tk.StringVar()
            self.status_label = ttk.Label(status_row, textvariable=self.status_var, style="Muted.TLabel", justify="left")
            self.status_label.pack(side="left", anchor="w")
            # long messages wrap instead of being cut off at the window edge
            status_row.bind("<Configure>", lambda e: self.status_label.configure(wraplength=max(200, e.width - 120)))
            self.connect_timer_var = tk.StringVar(value="")
            self.connect_timer_label = ttk.Label(status_row, textvariable=self.connect_timer_var, style="Muted.TLabel")
            self.connect_timer_label.pack(side="left", padx=(10, 0))
            self._connect_countdown_after = None
            self._connect_seconds_left = 0

        # -- language ----------------------------------------------------------
        def _retranslate(self):
            self.title(tr("app_title"))
            for widget, key in self._texts:
                widget.configure(text=tr(key))
            if self._status:
                self._set_status(self._status[0], *self._status[1])
            key, args, state = self._device
            self._set_device(key, args, state)
            self._fill_tree()

        def on_toggle_language(self):
            new = "en" if get_language() == "de" else "de"
            set_language(new)
            save_config({"lang": new})
            self._retranslate()
            self._update_connect_button()

        def _set_status(self, key, *args):
            self._status = (key, args)
            self.status_var.set(tr(key, *args))

        def _set_status_text(self, text):
            """Free text (progress lines); not re-translated on language change."""
            self._status = None
            self.status_var.set(text)

        def _set_device(self, key, args, state):
            self._device = (key, tuple(args), state)
            self.device_var.set(tr(key, *args))
            self.device_dot.configure(style={"ok": "Ok.TLabel", "bad": "Bad.TLabel"}.get(state, "Idle.TLabel"))
            if hasattr(self, "btn_connect"):
                self._update_connect_button()

        # -- appearance --------------------------------------------------------
        def _apply_theme(self):
            c = PALETTES[self.theme]
            try:
                self._style_widgets(c)
            except Exception:
                log.exception("Theme could not be applied completely")
            try:
                self.configure(bg=c["bg"])
                self.list_border.configure(bg=c["border"])
                self.action_border.configure(bg=c["border"])
                self.tree.tag_configure("odd", background=c["zebra"])
                self.tree.tag_configure("even", background=c["surface"])
            except Exception:
                log.exception("Window theme failed")
            self._dark_titlebar(self.theme == "dunkel")

        def _style_widgets(self, c):
            style = ttk.Style(self)
            try:
                style.theme_use("clam")
            except Exception:
                pass
            families = set(tkfont.families(self))
            family = "Segoe UI" if "Segoe UI" in families else tkfont.nametofont("TkDefaultFont").actual("family")
            for fname, weight in (("TkDefaultFont", "normal"), ("TkTextFont", "normal"),
                                  ("TkMenuFont", "normal"), ("TkHeadingFont", "bold")):
                try:
                    tkfont.nametofont(fname).configure(family=family, size=10, weight=weight)
                except Exception:
                    pass
            linespace = tkfont.nametofont("TkDefaultFont").metrics("linespace")

            style.configure(".", background=c["bg"], foreground=c["text"], font=(family, 10),
                            bordercolor=c["border"], focuscolor=c["bg"])
            style.configure("TFrame", background=c["bg"])
            style.configure("Card.TFrame", background=c["surface"])
            style.configure("TLabel", background=c["bg"], foreground=c["text"])
            style.configure("Muted.TLabel", background=c["bg"], foreground=c["muted"])
            style.configure("CardMuted.TLabel", background=c["surface"], foreground=c["muted"])
            style.configure("Title.TLabel", background=c["bg"], foreground=c["text"], font=(family, 20, "bold"))
            style.configure("Idle.TLabel", background=c["bg"], foreground=c["muted"], font=(family, 11))
            style.configure("Ok.TLabel", background=c["bg"], foreground=c["ok"], font=(family, 11))
            style.configure("Bad.TLabel", background=c["bg"], foreground=c["bad"], font=(family, 11))
            style.configure("TSeparator", background=c["border"])

            def button(name, bg, fg, hover, press, border=None, hover_fg=None):
                border = border or bg
                style.configure(name, background=bg, foreground=fg, bordercolor=border, lightcolor=border,
                                darkcolor=border, focuscolor=bg, focusthickness=0, relief="flat",
                                borderwidth=1, padding=(18, 8), anchor="center", font=(family, 10))
                style.map(
                    name,
                    background=[("disabled", c["disabled_bg"]), ("pressed", press), ("active", hover)],
                    bordercolor=[("disabled", c["disabled_bg"]), ("pressed", press), ("active", hover)],
                    lightcolor=[("disabled", c["disabled_bg"]), ("pressed", press), ("active", hover)],
                    darkcolor=[("disabled", c["disabled_bg"]), ("pressed", press), ("active", hover)],
                    foreground=[("disabled", c["disabled_fg"]), ("active", hover_fg or fg)],
                )

            button("TButton", c["btn"], c["text"], c["btn_hover"], c["btn_press"])
            button("Secondary.TButton", c["btn"], c["text"], c["btn_hover"], c["btn_press"])
            button("Accent.TButton", c["accent"], c["accent_text"], c["accent_hover"], c["accent_press"])
            # "Delete" is an outlined red button on the card: clearly different from the filled blue "Copy"
            button("Danger.TButton", c["surface"], c["danger"], c["danger"], c["danger_press"],
                   border=c["danger"], hover_fg=c["accent_text"])

            style.configure("TEntry", fieldbackground=c["surface"], foreground=c["text"],
                            bordercolor=c["border"], lightcolor=c["border"], darkcolor=c["border"],
                            insertcolor=c["text"], padding=(8, 6), relief="flat",
                            selectbackground=c["sel"], selectforeground=c["sel_text"])
            style.map("TEntry",
                      bordercolor=[("focus", c["accent"])], lightcolor=[("focus", c["accent"])],
                      darkcolor=[("focus", c["accent"])],
                      fieldbackground=[("disabled", c["disabled_bg"])],
                      foreground=[("disabled", c["disabled_fg"])])

            style.configure("TCheckbutton", background=c["surface"], foreground=c["text"],
                            focuscolor=c["surface"], indicatorcolor=c["surface"],
                            indicatorbackground=c["surface"], upperbordercolor=c["border"],
                            lowerbordercolor=c["border"], padding=(2, 2))
            style.map("TCheckbutton",
                      background=[("active", c["surface"])],
                      indicatorcolor=[("selected", c["accent"]), ("!selected", c["surface"])],
                      indicatorbackground=[("selected", c["accent"]), ("!selected", c["surface"])])

            style.configure("Treeview", background=c["surface"], fieldbackground=c["surface"],
                            foreground=c["text"], bordercolor=c["surface"], lightcolor=c["surface"],
                            darkcolor=c["surface"], borderwidth=0, relief="flat",
                            rowheight=linespace + 14, font=(family, 10))
            style.map("Treeview",
                      background=[("selected", c["sel"])], foreground=[("selected", c["sel_text"])])
            style.configure("Treeview.Heading", background=c["surface2"], foreground=c["muted"],
                            bordercolor=c["border"], lightcolor=c["surface2"], darkcolor=c["surface2"],
                            relief="flat", padding=(12, 9), font=(family, 9, "bold"))
            style.map("Treeview.Heading", background=[("active", c["btn_hover"])],
                      foreground=[("active", c["text"])])
            try:
                style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
            except Exception:
                pass

            style.configure("Modern.Horizontal.TProgressbar", troughcolor=c["trough"],
                            background=c["accent"], bordercolor=c["trough"], lightcolor=c["accent"],
                            darkcolor=c["accent"], thickness=8)

            try:  # slim scrollbar without arrows
                style.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {
                    "sticky": "ns",
                    "children": [("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
            except Exception:
                pass
            style.configure("Vertical.TScrollbar", background=c["thumb"], troughcolor=c["surface"],
                            bordercolor=c["surface"], lightcolor=c["thumb"], darkcolor=c["thumb"],
                            gripcount=0, relief="flat", width=12)
            style.map("Vertical.TScrollbar",
                      background=[("active", c["thumb_hover"]), ("pressed", c["thumb_hover"])],
                      lightcolor=[("active", c["thumb_hover"])], darkcolor=[("active", c["thumb_hover"])])

        def _dark_titlebar(self, dark):
            """Match the Windows 10/11 title bar to the theme."""
            try:
                import ctypes
                self.update_idletasks()
                hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
                value = ctypes.c_int(1 if dark else 0)
                for attribute in (20, 19):
                    if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                            hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value)) == 0:
                        break
            except Exception:
                pass

        def on_toggle_theme(self):
            self.theme = "hell" if self.theme == "dunkel" else "dunkel"
            save_config({"theme": self.theme})
            self._apply_theme()

        # -- helpers -------------------------------------------------------------
        def _select_all(self, event=None):
            self.tree.selection_set(self.tree.get_children())
            return "break"

        def _selected(self):
            return [self.row_to_rec[r] for r in self.tree.selection() if r in self.row_to_rec]

        def _update_selection(self):
            recs = self._selected()
            if recs:
                self.selection_var.set(tr("sel_some", len(recs), human_size(sum(r.size for r in recs))))
            else:
                self.selection_var.set(tr("sel_none"))

        def _post(self, fn):
            self.ui_queue.put(fn)

        def _pump(self):
            while True:
                try:
                    fn = self.ui_queue.get_nowait()
                except queue.Empty:
                    break
                try:
                    fn()
                except Exception:
                    log.exception("Error in the user interface")
            self.after(100, self._pump)

        def _update_connect_button(self):
            connected = self.client is not None and self.client.connected()
            if self.connecting:
                label = tr("btn_connecting")
                state = "disabled"
            elif self.busy:
                label = tr("btn_connected") if connected else tr("btn_connect")
                state = "disabled"
            elif connected:
                label = tr("btn_connected")
                state = "disabled"
            else:
                label = tr("btn_connect")
                state = "normal"
            self.btn_connect.configure(text=label, state=state)

        def _auto_connect(self):
            """Connect in the background on startup when a saved IP is available."""
            if self.client is None and not self.busy and self.ip_var.get().strip():
                self.on_connect(automatic=True)

        def _set_busy(self, busy):
            self.busy = busy
            state = "disabled" if busy else "normal"
            self._update_connect_button()
            self.btn_copy.configure(state=state)
            self.btn_delete.configure(state=state)
            self.btn_cancel.configure(state="normal" if busy else "disabled")

        def _on_close(self):
            self.cancel.set()
            save_config({"ip": self.ip_var.get().strip(), "target": self.target_var.get().strip()})
            if self.client:
                self.client.close()
            self.destroy()

        # -- list ------------------------------------------------------------------
        def _fill_tree(self):
            keep = {self.row_to_rec[r].key for r in self.tree.selection() if r in self.row_to_rec}
            for row in self.tree.get_children():
                self.tree.delete(row)
            self.row_to_rec.clear()
            needle = self.filter_var.get().strip().lower()
            recs = [r for r in self.recordings if needle in r.title.lower()]
            keyfun = {
                "title": lambda r: (r.title.lower(), r.stamp),
                "when": lambda r: r.stamp,
                "size": lambda r: r.size,
                "id": lambda r: r.id,
            }[self.sort_col]
            recs.sort(key=keyfun, reverse=self.sort_reverse)
            reselect = []
            for n, r in enumerate(recs):
                row = self.tree.insert(
                    "", "end",
                    values=(r.title, r.when.strftime(tr("datefmt")), human_size(r.size), r.id),
                    tags=("odd" if n % 2 else "even",),
                )
                self.row_to_rec[row] = r
                if r.key in keep:
                    reselect.append(row)
            if reselect:
                self.tree.selection_set(reselect)
            self.count_var.set(tr("count", len(recs), len(self.recordings)))
            for col, key in self.col_keys.items():
                arrow = (" ▼" if self.sort_reverse else " ▲") if col == self.sort_col else ""
                self.tree.heading(col, text=tr(key) + arrow)
            self._update_selection()

        def _sort(self, col):
            if self.sort_col == col:
                self.sort_reverse = not self.sort_reverse
            else:
                self.sort_col, self.sort_reverse = col, (col in ("when", "size"))
            self._fill_tree()

        # -- actions ---------------------------------------------------------------
        def on_pick_target(self):
            folder = filedialog.askdirectory(initialdir=self.target_var.get() or None)
            if folder:
                self.target_var.set(os.path.normpath(folder))

        def _start_connect_countdown(self, seconds=10):
            self._stop_connect_countdown()
            self._connect_seconds_left = seconds
            self._update_connect_countdown()

        def _update_connect_countdown(self):
            self.connect_timer_var.set(f"{self._connect_seconds_left} s")
            if self._connect_seconds_left > 0 and self.connecting:
                self._connect_seconds_left -= 1
                self._connect_countdown_after = self.after(1000, self._update_connect_countdown)

        def _stop_connect_countdown(self):
            if self._connect_countdown_after is not None:
                try:
                    self.after_cancel(self._connect_countdown_after)
                except Exception:
                    pass
                self._connect_countdown_after = None
            self.connect_timer_var.set("")

        def on_connect(self, automatic=False):
            if self.connecting or self.busy:
                return
            if self.client is not None and self.client.connected():
                self._refresh_device_status()
                self._update_connect_button()
                return
            ip = self.ip_var.get().strip()
            if not ip:
                messagebox.showwarning(tr("ip_missing_title"), tr("ip_missing_msg"))
                return
            self.connecting = True
            self._set_busy(True)
            self._update_connect_button()
            self._set_status("connecting", ip)
            # Show the same animated activity indicator used during deletion.
            self.progress.configure(mode="indeterminate", value=0)
            self.progress.start(12)
            self._start_connect_countdown(10)

            def work():
                try:
                    client = Recorder(ip)
                    client.connect()
                    items = client.list_recordings()
                except Exception as exc:
                    log.exception("Connecting failed")
                    msg = str(exc)
                    # No answer at all: one short hint instead of the raw error text
                    # (the details are in the log).
                    shown = TrKey("conn_unreachable") if isinstance(exc, (ProtocolTimeout, OSError)) else msg

                    def failed():
                        self.connecting = False
                        self.client = None
                        self._set_device("disconnected", (), "bad")
                        self._set_status("error", shown)
                        self._update_connect_button()
                        text = tr("conn_failed_msg", shown, LOG_PATH)
                        if automatic:
                            messagebox.showwarning(tr("conn_failed_title"), text)
                        else:
                            messagebox.showerror(tr("conn_failed_title"), text)
                    self._post(failed)
                else:
                    def done():
                        if self.client:
                            self.client.close()
                        self.client = client
                        self.connecting = False
                        self.recordings = items
                        self._set_device("device_info", (client.device_name, client.drive_label), "ok")
                        self._update_connect_button()
                        self._fill_tree()
                        self._set_status("loaded", len(items))
                        save_config({"ip": ip, "target": self.target_var.get().strip()})
                    self._post(done)
                def finish():
                    self.connecting = False
                    self._stop_connect_countdown()
                    self.progress.stop()
                    self.progress.configure(mode="determinate", value=0)
                    self._set_busy(False)
                    self._update_connect_button()
                self._post(finish)

            threading.Thread(target=work, daemon=True).start()

        def on_cancel(self):
            self.cancel.set()
            self._set_status("cancelling")

        def on_copy(self):
            selected = self._selected()
            if not selected:
                messagebox.showinfo(tr("nothing_selected_title"), tr("nothing_selected_copy"))
                return
            target = self.target_var.get().strip()
            if not target:
                messagebox.showwarning(tr("target_missing_title"), tr("target_missing_msg"))
                return
            try:
                os.makedirs(target, exist_ok=True)
            except OSError as exc:
                messagebox.showerror(tr("target_error_title"), tr("target_error_msg", exc))
                return
            need = sum(r.size for r in selected)
            try:
                import shutil
                free = shutil.disk_usage(target).free
                if free < need * 1.02:
                    if not messagebox.askyesno(tr("space_title"), tr("space_msg", human_size(need), human_size(free))):
                        return
            except Exception:
                pass
            if not self.client:
                messagebox.showinfo(tr("need_connect_title"), tr("need_connect_msg"))
                return
            save_config({"ip": self.ip_var.get().strip(), "target": target})
            self.cancel.clear()
            self._set_busy(True)
            skip = self.skip_var.get()
            first_client = self.client
            ip = self.ip_var.get().strip()

            def work():
                results = []
                client = first_client
                try:
                    for n, rec in enumerate(selected, 1):
                        if self.cancel.is_set():
                            break
                        prefix = "(%d/%d) %s" % (n, len(selected), rec.title)
                        self._post(lambda p=prefix: self._set_status_text(p + " …"))
                        started = time.time()

                        def progress(done, total, p=prefix, started=started):
                            pct = 100.0 * done / total if total else 0
                            speed = done / max(time.time() - started, 0.1)
                            text = tr("progress_text", p, human_size(done), human_size(total), pct, human_size(speed))
                            self._post(lambda: (self.progress.configure(value=pct), self._set_status_text(text)))

                        try:
                            if not client.connected():
                                client = Recorder(ip)
                                client.connect()
                                fresh = client.list_recordings()
                                by_key = {r.key: r for r in fresh}
                                if rec.key not in by_key:
                                    raise ProtocolError(tr("not_in_list"))
                                rec = by_key[rec.key]
                                self.client = client
                                self._post(self._refresh_device_status)
                            with client.lock:
                                status, folder = client.copy_recording(
                                    rec, target, progress, self.cancel, skip)
                            results.append((rec.title, status))
                        except Cancelled:
                            results.append((rec.title, "cancelled"))
                            break
                        except Exception as exc:
                            log.exception("Copying failed")
                            results.append((rec.title, "error:%s" % exc))
                            client.close()
                finally:
                    self._post(lambda: self._copy_done(results))

            threading.Thread(target=work, daemon=True).start()

        def on_delete(self):
            selected = self._selected()
            if not selected:
                messagebox.showinfo(tr("nothing_selected_title"), tr("nothing_selected_delete"))
                return
            if not self.client:
                messagebox.showinfo(tr("need_connect_title"), tr("need_connect_msg"))
                return
            target = self.target_var.get().strip()
            no_copy = [r for r in selected if not copy_is_complete(r, target)]

            def describe(r):
                return "• %s (%s, %s)" % (r.title, r.when.strftime(tr("datefmt")), human_size(r.size))

            lines = [describe(r) for r in selected[:12]]
            if len(selected) > 12:
                lines.append(tr("and_more", len(selected) - 12))
            text = tr("delete_header") + "\n".join(lines)
            if no_copy:
                text += tr("delete_nocopy", len(no_copy)) + "\n".join(describe(r) for r in no_copy[:12])
            text += tr("delete_really")
            if not messagebox.askyesno(tr("delete_title"), text, icon="warning", default="no"):
                return
            if no_copy and not messagebox.askyesno(
                tr("nocopy_title"), tr("nocopy_msg", len(no_copy)), icon="warning", default="no",
            ):
                return
            self._set_busy(True)
            # Give immediate visual feedback before the background worker starts.
            self._set_status("deleting", 1, len(selected), selected[0].title)
            self.progress.configure(mode="indeterminate", value=0)
            self.progress.start(12)
            ip = self.ip_var.get().strip()
            first_client = self.client

            def work():
                results = []
                items = None
                try:
                    cl = first_client
                    if not cl.connected():
                        # connection was lost: reconnect automatically, the selection is kept
                        self._post(lambda: self._set_status("reconnecting"))
                        try:
                            cl = Recorder(ip)
                            cl.connect()
                            self.client = cl
                            self._post(self._refresh_device_status)
                        except Exception as exc:
                            log.exception("Reconnecting failed")
                            results.append((tr("connection"), "error:%s" % exc))
                            cl = None
                            self._post(self._refresh_device_status)
                    if cl is not None:
                        with cl.lock:
                            for n, rec in enumerate(selected, 1):
                                self._post(lambda n=n, t=rec.title: self._set_status(
                                    "deleting", n, len(selected), t))
                                try:
                                    cl.delete_recording(rec)
                                    results.append((rec.title, "deleted"))
                                except Exception as exc:
                                    log.exception("Deleting failed")
                                    results.append((rec.title, "error:%s" % exc))
                                    break
                            try:
                                items = cl.list_recordings()
                            except Exception:
                                log.exception("List not readable after deleting")
                                items = None
                finally:
                    def done():
                        if items is not None:
                            self.recordings = items
                            self._fill_tree()
                        self.progress.stop()
                        self.progress.configure(mode="determinate", value=0)
                        self._set_busy(False)
                        self._set_status("done")
                        self._refresh_device_status()
                        messagebox.showinfo(tr("result_title"), self._format_results(results))
                    self._post(done)

            threading.Thread(target=work, daemon=True).start()

        def _format_results(self, results):
            labels = {
                "ok": tr("res_ok"), "skipped": tr("res_skipped"),
                "size_differs": tr("res_size_diff"), "cancelled": tr("res_cancelled"),
                "deleted": tr("res_deleted"),
            }
            lines = []
            for title, status in results:
                if status.startswith("error:"):
                    text = tr("error", status[6:])
                else:
                    text = labels.get(status, status)
                lines.append("%s: %s" % (title, text))
            return "\n".join(lines)

        def _refresh_device_status(self):
            """Keep the device indicator in sync with the actual socket state."""
            if self.client is not None and self.client.connected():
                self._set_device(
                    "device_info",
                    (self.client.device_name, self.client.drive_label),
                    "ok",
                )
            else:
                self._set_device("disconnected", (), "bad")
            self._update_connect_button()

        def _copy_done(self, results):
            self._set_busy(False)
            self._fill_tree()
            self.progress.configure(value=0)
            self._set_status("done" if results else "nothing_copied")
            if results:
                messagebox.showinfo(tr("result_title"), self._format_results(results))
            self._refresh_device_status()

        # -- keep-alive --------------------------------------------------------------
        def _keepalive_tick(self):
            c = self.client
            if c and c.connected() and not self.busy and c.lock.acquire(blocking=False):
                try:
                    c.keepalive()
                    self.ka_misses = 0
                except ProtocolTimeout:
                    # a single missing answer is not yet a lost connection
                    if self.ka_misses < 2:
                        self.ka_misses += 1
                        log.warning("Keep-alive without answer (%d)", self.ka_misses)
                    else:
                        log.exception("Keep-alive failed")
                        c.close()
                        self.ka_misses = 0
                        self._set_device("disconnected", (), "bad")
                except Exception:
                    log.exception("Keep-alive failed")
                    c.close()
                    self._set_device("disconnected", (), "bad")
                finally:
                    c.lock.release()
            self.after(int(KEEPALIVE_SECONDS * 1000), self._keepalive_tick)

    App().mainloop()


# --------------------------------------------------------------------------
# Command line (for testing and troubleshooting) / Kommandozeile
# --------------------------------------------------------------------------
def run_cli(args):
    ip = args.ip or load_config().get("ip", DEFAULT_IP)
    if not ip:
        sys.exit(tr("cli_no_ip"))
    client = Recorder(ip, args.port)
    client.connect()
    print(tr("cli_connected", client.device_name, client.drive_label))
    items = client.list_recordings()
    if args.list:
        for r in sorted(items, key=lambda r: r.stamp):
            print("%5d  %s  %10s  %s" % (r.id, r.when.strftime("%Y-%m-%d %H:%M:%S"), human_size(r.size), r.title))
        return
    if args.delete is not None:
        match = [r for r in items if r.id == args.delete]
        if not match:
            sys.exit(tr("cli_no_id", args.delete))
        rec = match[0]
        print(tr("cli_to_delete", rec.title, rec.when.strftime(tr("datefmt")), human_size(rec.size)))
        if input(tr("cli_confirm")).strip().lower() not in ("ja", "j", "yes", "y"):
            sys.exit(tr("cli_cancelled"))
        client.delete_recording(rec)
        print(tr("cli_deleted"))
        return
    if args.copy is not None:
        match = [r for r in items if r.id == args.copy]
        if not match:
            sys.exit(tr("cli_no_id", args.copy))
        rec = match[0]
        target = args.target or DEFAULT_TARGET
        started = time.time()

        def progress(done, total):
            print("\r%s / %s" % (human_size(done), human_size(total)), end="", flush=True)

        status, folder = client.copy_recording(rec, target, progress)
        print("\n%s -> %s (%.1f s)" % (status, folder, time.time() - started))




def main():
    parser = argparse.ArgumentParser(description="Copy, list and delete recordings of a TechniSat receiver")
    parser.add_argument("--ip", help="IP address of the recorder")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--list", "--liste", dest="list", action="store_true", help="list recordings and exit")
    parser.add_argument("--copy", "--kopiere", dest="copy", type=int, metavar="ID", help="copy the recording with this ID")
    parser.add_argument("--delete", "--loesche", dest="delete", type=int, metavar="ID",
                        help="delete the recording with this ID on the recorder")
    parser.add_argument("--target", "--ziel", dest="target", help="target folder for --copy")
    parser.add_argument("--lang", choices=("de", "en"), help="language of messages")
    args = parser.parse_args()
    setup_logging()
    lang = args.lang or load_config().get("lang") or LANGUAGE
    set_language(detect_language() if lang == "auto" else lang)
    try:
        if args.list or args.copy is not None or args.delete is not None:
            run_cli(args)
        else:
            run_gui()
    except Exception:
        log.exception("Unexpected error")
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
