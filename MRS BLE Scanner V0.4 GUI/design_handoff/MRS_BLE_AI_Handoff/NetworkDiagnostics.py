"""
Network Diagnostics Module for MRS BLE Scanner V0.2
Analyzes AT command logs and generates PDF diagnostic reports
"""

import re
from datetime import datetime
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass


@dataclass
class DiagnosticResult:
    """Container for diagnostic analysis results"""
    timestamp: str
    device_imei: str
    
    # Layer status
    sim_ready: bool
    imsi: Optional[str]
    imei: Optional[str]
    
    cereg_status: Optional[str]
    cereg_registered: bool
    cereg_code: Optional[str]
    
    netopen_success: bool
    cipopen_success: bool
    cipsend_success: bool
    ack_received: bool
    
    # Signal quality
    rsrp: Optional[int]
    snr: Optional[int]
    rsrp_quality: Optional[str]
    snr_quality: Optional[str]
    
    # Server configuration
    server_ip: Optional[str]
    server_port: Optional[str]
    apn: Optional[str]
    
    # Packet info
    packet_sent: Optional[str]
    packet_bytes: Optional[int]
    
    # Overall status
    overall_status: str  # HEALTHY, PARTIAL, FAILED
    failure_layer: Optional[str]
    root_cause: str
    recommendations: List[str]
    
    # Raw logs
    raw_logs: List[str]


class NetworkDiagnostics:
    """Analyzes NB-IoT network logs and generates diagnostic reports"""
    
    def __init__(self):
        self.log_buffer: List[Tuple[str, str]] = []  # (timestamp, data)
        self.last_test_packet_time = None
        self.analysis_timeout = 15  # seconds after TEST_PACKET to analyze
        
    def add_log(self, timestamp: str, data: str):
        """Add a log entry to the buffer"""
        self.log_buffer.append((timestamp, data))
        
        # Keep only last 500 entries
        if len(self.log_buffer) > 500:
            self.log_buffer = self.log_buffer[-500:]
    
    def detect_test_packet_end(self, data: str) -> bool:
        """
        Detect if TEST_PACKET sequence has ended
        End markers cover both SIMCom and Quectel NB-IoT modems:
        - AT+CIPCLOSE / +QICLOSE (connection closed)
        - AT+NETCLOSE (network closed)
        - AT+QCSLEEP / +QCSLEEP (going to sleep)
        - AT+CFUN=0 or AT+CFUN=4 (modem off/airplane mode)
        - SEND OK (Quectel NB-IoT successful send)
        - CLOSE OK (socket closed)
        """
        end_markers = [
            'AT+CIPCLOSE',
            '+QICLOSE',
            'CLOSE OK',
            'AT+NETCLOSE', 
            '+QCSLEEP',
            'QCSLEEP',
            'AT+CFUN=0',
            'AT+CFUN=4'
        ]
        
        return any(marker in data for marker in end_markers)
    
    def analyze_logs(self, device_imei: str = "Unknown") -> DiagnosticResult:
        """Analyze the log buffer and return diagnostic results"""
        
        # Extract relevant data from logs
        sim_ready = False
        imsi = None
        imei = None
        cereg_status = None
        cereg_registered = False
        cereg_code = None
        netopen_success = False
        cipopen_success = False
        cipsend_success = False
        ack_received = False
        rsrp = None
        snr = None
        packet_sent = None
        packet_bytes = None
        server_ip = None
        server_port = None
        apn = None
        
        # Track previous line for multi-line AT response parsing
        prev_data = ""
        
        # Analyze logs
        for timestamp, data in self.log_buffer:
            # SIM Ready - multiple patterns across firmware variants
            if 'SIM Ready' in data or '+CPIN: READY' in data or 'CPIN:READY' in data:
                sim_ready = True
            
            # IMSI - standard AT+CIMI flow: command on one line, 15-digit response on next
            imsi_match = re.search(r'AT\+CIMI.*?(\d{15})', data, re.DOTALL)
            if imsi_match:
                imsi = imsi_match.group(1)
            elif re.match(r'^\d{15}$', data.strip()):
                imsi = data.strip()
                sim_ready = True  # If IMSI is visible, SIM is working
            # Also catch IMSI embedded in other output
            elif not imsi:
                imsi_embedded = re.search(r'IMSI[:\s]+(\d{15})', data, re.IGNORECASE)
                if imsi_embedded:
                    imsi = imsi_embedded.group(1)
                    sim_ready = True
            
            # IMEI - multiple patterns
            imei_match = re.search(r'\+CGSN:\s*"?(\d{15})"?', data)
            if imei_match:
                imei = imei_match.group(1)
            elif not imei:
                # Catch standalone IMEI response or IMEI: prefix
                imei_alt = re.search(r'(?:IMEI[:\s]+|^)(\d{15})$', data.strip(), re.IGNORECASE)
                if imei_alt:
                    imei = imei_alt.group(1)
            
            # CEREG status
            cereg_match = re.search(r'\+CEREG:\s*(\d+),(\d+)', data)
            if cereg_match:
                mode = cereg_match.group(1)
                status = cereg_match.group(2)
                cereg_code = f"{mode},{status}"
                
                if status == '1' or status == '5':
                    cereg_registered = True
                    cereg_status = "Registered (Home)" if status == '1' else "Registered (Roaming)"
                elif status == '2':
                    cereg_status = "Searching"
                elif status == '3':
                    cereg_status = "Registration Denied"
                elif status == '0':
                    cereg_status = "Not Registered"
            
            # PDP Context / Network Open - covers both SIMCom and Quectel modems
            # SIMCom: +NETOPEN: 0
            # Quectel NB-IoT: +CGACT or AT+CGACT=1,1 with OK, or +QIACT
            if '+NETOPEN: 0' in data or ('AT+NETOPEN' in data and 'OK' in data):
                netopen_success = True
            if '+CGACT: 1,1' in data or 'AT+CGACT=1' in data:
                netopen_success = True  # PDP context activated
            if '+QIACT' in data:
                netopen_success = True
            # If CGDCONT was set and we got IP, PDP is working
            if '+CGPADDR:' in data and re.search(r'\d+\.\d+\.\d+\.\d+', data):
                netopen_success = True
            
            # Socket Open - covers both SIMCom and Quectel
            # SIMCom: +CIPOPEN: 1,0
            # Quectel: +QIOPEN: 0,0 or CONNECT OK
            if '+CIPOPEN: 1,0' in data or '+CIPOPEN: 0,0' in data:
                cipopen_success = True
            qiopen_match = re.search(r'\+QIOPEN:\s*\d+,\s*0', data)
            if qiopen_match:
                cipopen_success = True
            if 'CONNECT OK' in data:
                cipopen_success = True
            # If we see AT+CIPOPEN or AT+QIOPEN followed by data send, socket opened
            if 'AT+CIPOPEN' in data or 'AT+QIOPEN' in data:
                cipopen_success = True  # Attempt counts — send success confirms
            
            # Data Send - covers both SIMCom and Quectel
            # SIMCom: +CIPSEND: 1,XX,XX
            # Quectel: SEND OK, +QISEND: 0,XX,XX, or DATA ACCEPT
            cipsend_match = re.search(r'\+CIPSEND:\s*\d+,(\d+),(\d+)', data)
            if cipsend_match:
                requested = int(cipsend_match.group(1))
                sent = int(cipsend_match.group(2))
                if requested == sent:
                    cipsend_success = True
                    packet_bytes = sent
            qisend_match = re.search(r'\+QISEND:\s*\d+,(\d+),(\d+)', data)
            if qisend_match:
                cipsend_success = True
                packet_bytes = int(qisend_match.group(2))
            if 'SEND OK' in data:
                cipsend_success = True
            if 'DATA ACCEPT' in data:
                cipsend_success = True
            # Also detect successful send from firmware log
            if re.search(r'send\s+(\d+)\s+byte', data, re.IGNORECASE):
                cipsend_success = True
                bytes_match = re.search(r'send\s+(\d+)\s+byte', data, re.IGNORECASE)
                if bytes_match:
                    packet_bytes = int(bytes_match.group(1))
            
            # Packet data
            packet_match = re.search(r'(06[0-9a-fA-F]{20,})', data)
            if packet_match:
                packet_sent = packet_match.group(1)
            
            # ACK / Server response - covers both SIMCom and Quectel
            # SIMCom: +CIPRXGET with ACK
            # Quectel: +QIRD:, +QIURC: "recv", or any recv data indication
            if 'ACK' in data:
                ack_received = True
            if '+CIPRXGET' in data:
                ack_received = True
            if '+QIRD:' in data:
                ack_received = True
            if '+QIURC: "recv"' in data or '+QIURC:"recv"' in data:
                ack_received = True
            # Server response data (hex payload received back)
            if re.search(r'recv.*\d+\s*byte', data, re.IGNORECASE):
                ack_received = True
            # Firmware-level success message
            if 'server ok' in data.lower() or 'svr ack' in data.lower() or 'svr ok' in data.lower():
                ack_received = True
            
            # Signal quality
            rsrp_match = re.search(r'RSRP[:\s]+(-?\d+)', data, re.IGNORECASE)
            if rsrp_match:
                rsrp = int(rsrp_match.group(1))
            
            snr_match = re.search(r'SNR[:\s]+(-?\d+)', data, re.IGNORECASE)
            if snr_match:
                snr = int(snr_match.group(1))
            
            # Server IP and Port extraction - multiple patterns
            
            # Pattern 1: CIPOPEN command: AT+CIPOPEN=1,"UDP","47.xxx.xxx.xxx",5000
            cipopen_match = re.search(r'CIPOPEN[^"]*"[^"]*"[^"]*"([^"]+)"[^,]*,(\d+)', data)
            if cipopen_match:
                server_ip = cipopen_match.group(1)
                server_port = cipopen_match.group(2)
            
            # Pattern 2: QIOPEN command: AT+QIOPEN=1,1,"UDP","47.xxx.xxx.xxx",5000
            qiopen_match = re.search(r'QIOPEN[^"]*"[^"]*"[^"]*"([^"]+)"[^,]*,(\d+)', data)
            if qiopen_match:
                server_ip = qiopen_match.group(1)
                server_port = qiopen_match.group(2)
            
            # Pattern 3: NB_SHOW response: Server: 47.xxx.xxx.xxx:8080 or Server: IP PORT
            server_match = re.search(r'Server[:\s]+([0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3})[:\s]+(\d+)', data, re.IGNORECASE)
            if server_match:
                server_ip = server_match.group(1)
                server_port = server_match.group(2)
            
            # Pattern 4: SVR_IP= or SERVER_IP= or IP= patterns (NB_SHOW firmware variants)
            svrip_match = re.search(r'(?:SVR_IP|SERVER_IP|SVR|Svr)[=:\s]+([0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3})', data, re.IGNORECASE)
            if svrip_match and not server_ip:
                server_ip = svrip_match.group(1)
            
            # Pattern 5: SVR_PORT= or SERVER_PORT= or PORT= patterns
            svrport_match = re.search(r'(?:SVR_PORT|SERVER_PORT|PORT)[=:\s]+(\d{2,5})', data, re.IGNORECASE)
            if svrport_match and not server_port:
                server_port = svrport_match.group(1)
            
            # Pattern 6: Any bare public IP:PORT pair (not local, not 0.x, not 255.x)
            # e.g. "47.245.56.17,8080" or "47.245.56.17:8080" or "= 47.245.56.17 8080"
            if not server_ip:
                bare_ip_match = re.search(
                    r'(?<![\d.])([1-9][0-9]{1,2}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3})[,:\s]+(\d{4,5})(?![\d])',
                    data
                )
                if bare_ip_match:
                    candidate_ip = bare_ip_match.group(1)
                    candidate_port = bare_ip_match.group(2)
                    # Exclude private/loopback ranges
                    if not candidate_ip.startswith(('10.', '172.', '192.168.', '127.', '0.', '255.')):
                        server_ip = candidate_ip
                        server_port = candidate_port
            
            # Pattern 7: CSTT or QICSGP with APN-like string that contains IP config
            # e.g. AT+CSTT="m2mxnbiot","47.245.56.17","8080" (some firmware)
            cstt_match = re.search(r'CSTT[^"]*"[^"]*"[^"]*"([0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3})"[^,]*,"?(\d+)', data)
            if cstt_match and not server_ip:
                server_ip = cstt_match.group(1)
                server_port = cstt_match.group(2)
            
            # Pattern 8: READ_SET / firmware config dump: "IP: 103.xxx.xxx.xxx" or "IP=47.xxx"
            if not server_ip:
                readset_ip = re.search(r'\bIP[=:\s]+([0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3})', data, re.IGNORECASE)
                if readset_ip:
                    candidate = readset_ip.group(1)
                    # Exclude private/loopback
                    if not candidate.startswith(('10.', '172.', '192.168.', '127.', '0.', '255.')):
                        server_ip = candidate
            
            # Pattern 9: READ_SET port: "PORT: 9000" or "PORT=5000"
            if not server_port:
                readset_port = re.search(r'\bPORT[=:\s]+(\d{2,5})', data, re.IGNORECASE)
                if readset_port:
                    server_port = readset_port.group(1)
            
            # APN extraction - multiple patterns
            # From AT+CGDCONT=1,"IP","m2mxnbiot" - find ALL quoted strings, pick first real APN
            if re.search(r'(?:CGDCONT|QICSGP|CSTT)', data, re.IGNORECASE):
                all_quoted = re.findall(r'"([^"]+)"', data)
                for candidate in all_quoted:
                    if (candidate.upper() not in ('IP', 'IPV6', 'IPV4V6', 'PPP', 'UDP', 'TCP')
                            and not re.match(r'^[0-9.]+$', candidate)
                            and len(candidate) > 2):
                        apn = candidate
                        break
            
            # Fallback APN: plain "APN: m2mxnbiot" style from NB_SHOW
            if not apn:
                apn_nb_match = re.search(r'APN[:\s]+([a-zA-Z0-9._-]+)', data, re.IGNORECASE)
                if apn_nb_match:
                    apn_candidate = apn_nb_match.group(1)
                    if apn_candidate.upper() not in ('IP', 'IPV6', 'PPP'):
                        apn = apn_candidate
        
        # Determine signal quality
        rsrp_quality = self._evaluate_rsrp(rsrp) if rsrp else None
        snr_quality = self._evaluate_snr(snr) if snr else None
        
        # Determine overall status and failure point
        overall_status, failure_layer, root_cause, recommendations = self._determine_status(
            sim_ready, imsi, cereg_registered, cereg_status, cereg_code,
            netopen_success, cipopen_success, cipsend_success, ack_received,
            rsrp, snr, rsrp_quality, snr_quality
        )
        
        # Use provided IMEI or extracted IMEI
        final_imei = device_imei if device_imei != "Unknown" else (imei or "Unknown")
        
        return DiagnosticResult(
            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            device_imei=final_imei,
            sim_ready=sim_ready,
            imsi=imsi,
            imei=imei,
            cereg_status=cereg_status,
            cereg_registered=cereg_registered,
            cereg_code=cereg_code,
            netopen_success=netopen_success,
            cipopen_success=cipopen_success,
            cipsend_success=cipsend_success,
            ack_received=ack_received,
            rsrp=rsrp,
            snr=snr,
            rsrp_quality=rsrp_quality,
            snr_quality=snr_quality,
            server_ip=server_ip,
            server_port=server_port,
            apn=apn,
            packet_sent=packet_sent,
            packet_bytes=packet_bytes,
            overall_status=overall_status,
            failure_layer=failure_layer,
            root_cause=root_cause,
            recommendations=recommendations,
            raw_logs=[f"[{ts}] {data}" for ts, data in self.log_buffer[-100:]]
        )
    
    def _evaluate_rsrp(self, rsrp: int) -> str:
        """Evaluate RSRP quality"""
        if rsrp >= -85:
            return "Excellent"
        elif rsrp >= -95:
            return "Good"
        elif rsrp >= -105:
            return "Weak"
        else:
            return "Poor"
    
    def _evaluate_snr(self, snr: int) -> str:
        """Evaluate SNR quality"""
        if snr > 5:
            return "Excellent"
        elif snr >= 0:
            return "Good"
        elif snr >= -5:
            return "Marginal"
        else:
            return "Poor"
    
    def _determine_status(
        self, sim_ready, imsi, cereg_registered, cereg_status, cereg_code,
        netopen_success, cipopen_success, cipsend_success, ack_received,
        rsrp, snr, rsrp_quality, snr_quality
    ) -> Tuple[str, Optional[str], str, List[str]]:
        """
        Determine overall status and provide diagnosis
        Returns: (overall_status, failure_layer, root_cause, recommendations)
        
        SIMPLE LOGIC: If ACK received or data sent successfully = SUCCESS
        Only check SIM/IMSI if device completely failed to communicate
        """
        
        recommendations = []
        
        # ============================================================
        # PRIORITY 1: Check if device successfully communicated
        # ============================================================
        # If ACK received OR data sent successfully, device is working!
        # Don't confuse users with SIM/IMSI checks when device is clearly working
        device_communicated = ack_received or cipsend_success
        
        if device_communicated:
            # Device is working! Skip SIM/IMSI checks entirely
            # Jump directly to checking what level of success we have
            
            if ack_received:
                # Perfect! Full success
                return (
                    "HEALTHY",
                    None,
                    "Device is operating normally - server acknowledged data transmission",
                    ["All systems operating normally", "Data successfully transmitted and acknowledged"]
                )
            elif cipsend_success:
                # Partial success - sent but no ACK
                return (
                    "PARTIAL",
                    "Layer 4: Server Response",
                    "Packet sent successfully but no server acknowledgment received",
                    [
                        "Data was transmitted over NB-IoT network successfully",
                        "Server may not have received packet (UDP is connectionless)",
                        "Check server logs to verify packet arrival",
                        "Verify server is online and responding"
                    ]
                )
        
        # ============================================================
        # PRIORITY 2: Device didn't communicate - now check why
        # ============================================================
        
        # Only check SIM if device completely failed
        if not sim_ready and not cereg_registered:
            return (
                "FAILED",
                "Layer 1: SIM",
                "SIM card not detected or not ready",
                [
                    "Check if SIM card is properly inserted",
                    "Verify SIM card is activated",
                    "Try removing and reinserting SIM card",
                    "Contact carrier to verify SIM status"
                ]
            )
        
        # Layer 2: Registration
        if not cereg_registered:
            if cereg_status == "Searching":
                return (
                    "FAILED",
                    "Layer 2: Registration",
                    f"Modem is searching for network but cannot register (CEREG: {cereg_code})",
                    [
                        "Move device to location with better NB-IoT coverage",
                        "Check if area has NB-IoT network coverage",
                        "Verify SIM is activated for NB-IoT service",
                        "Wait 2-3 minutes for network registration",
                        "Check antenna connection",
                        f"Current signal: RSRP={rsrp}dBm, SNR={snr}dB" if rsrp else "Signal quality unknown"
                    ]
                )
            elif cereg_status == "Registration Denied":
                return (
                    "FAILED",
                    "Layer 2: Registration",
                    f"Network registration denied by carrier (CEREG: {cereg_code})",
                    [
                        "Verify IMEI is whitelisted with carrier",
                        "Check if SIM has active NB-IoT subscription",
                        "Verify APN settings (should be: m2mxnbiot)",
                        "Contact carrier to check account status",
                        f"Device IMEI: {imsi}"
                    ]
                )
            else:
                return (
                    "FAILED",
                    "Layer 2: Registration",
                    f"Not registered to network (CEREG: {cereg_code or 'unknown'})",
                    [
                        "Check network coverage in current location",
                        "Verify SIM card is for NB-IoT network",
                        "Restart device and retry",
                        "Contact carrier support"
                    ]
                )
        
        # Layer 3: PDP Context
        if not netopen_success:
            return (
                "FAILED",
                "Layer 3: PDP Context",
                "Failed to open network PDP context (NETOPEN failed)",
                [
                    "Verify APN configuration: m2mxnbiot",
                    "Check if data service is enabled on SIM",
                    "Network may be temporarily unavailable",
                    "Try sending TEST_PACKET again",
                    f"Registration OK (CEREG: {cereg_code}), but PDP context failed"
                ]
            )
        
        # Layer 4: UDP Socket
        if not cipopen_success:
            return (
                "FAILED",
                "Layer 4: UDP Socket",
                "Failed to open UDP socket (CIPOPEN failed)",
                [
                    "Network context is open but socket creation failed",
                    "Server may be unreachable",
                    "Check firewall settings on server side",
                    "Verify UDP port 5000 is accessible",
                    "Try sending TEST_PACKET again"
                ]
            )
        
        if not cipsend_success:
            return (
                "FAILED",
                "Layer 4: Data Transmission",
                "Failed to send data packet (CIPSEND failed)",
                [
                    "Socket is open but data transmission failed",
                    "Network connection may be unstable",
                    "Check signal quality",
                    f"Signal: RSRP={rsrp}dBm ({rsrp_quality}), SNR={snr}dB ({snr_quality})" if rsrp else "Check signal strength",
                    "Retry transmission"
                ]
            )
        
        # Check ACK
        if not ack_received:
            return (
                "PARTIAL",
                "Layer 4: Server Response",
                "Packet sent successfully but no ACK received from server",
                [
                    "Data was transmitted over NB-IoT network",
                    "Server may not have received the packet (UDP is connectionless)",
                    "Server may be offline or not responding",
                    "Check server logs to verify packet arrival",
                    "This is normal for UDP - no delivery guarantee",
                    f"Packet sent: {packet_bytes} bytes" if packet_bytes else "Packet transmitted"
                ]
            )
        
        # Check signal quality for warnings
        if rsrp and rsrp < -105:
            recommendations.append(f"⚠️ Weak signal: RSRP={rsrp}dBm ({rsrp_quality})")
        if snr and snr < 0:
            recommendations.append(f"⚠️ Poor SNR: {snr}dB ({snr_quality})")
        
        if not recommendations:
            recommendations = [
                "✅ All systems operating normally",
                "Device successfully registered and transmitted data",
                "Server acknowledged packet receipt",
                f"Signal quality: RSRP={rsrp}dBm ({rsrp_quality}), SNR={snr}dB ({snr_quality})" if rsrp else "Signal quality good"
            ]
        
        # All checks passed
        return (
            "HEALTHY",
            None,
            "Device is operating normally. All layers functional.",
            recommendations
        )
    
    def clear_logs(self):
        """Clear the log buffer"""
        self.log_buffer.clear()
