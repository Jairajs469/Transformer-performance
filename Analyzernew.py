import os
import google.generativeai as genai
import sys
import math
from datetime import datetime

# PyQt5 imports
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox,
    QLineEdit, QPushButton, QTextEdit, QTabWidget, QLabel, QComboBox,
    QMessageBox, QSizePolicy, QScrollArea
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QPalette, QColor

# Plotting with proper memory management
import matplotlib
matplotlib.use('Qt5Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import gc

# Optional: for ESP32 / hardware serial reading
try:
    import serial
    from serial.tools import list_ports
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False
# Configure Gemini API
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    GEMINI_MODEL = genai.GenerativeModel('gemini-1.5-flash')
else:
    GEMINI_MODEL = None


class TransformerApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Transformer Performance Analyzer - Advanced Dashboard")
        self.setGeometry(100, 100, 1200, 700)

        # Apply modern styling
        self.apply_stylesheet()

        # Data storage
        self.data_history = []
        self.all_day_history = []
        self.serial_conn = None

        # Matplotlib figure management
        self.current_figures = []

        self.init_ui()

    def apply_stylesheet(self):
        """Apply modern, professional styling to the application"""
        self.setStyleSheet("""
            QWidget {
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 10pt;
                background-color: #f5f5f5;
            }
            QGroupBox {
                border: 2px solid #3498db;
                border-radius: 6px;
                margin-top: 12px;
                padding-top: 10px;
                font-weight: bold;
                background-color: white;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
                color: #2c3e50;
            }
            QPushButton {
                background-color: #3498db;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
                min-width: 120px;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
            QPushButton:pressed {
                background-color: #21618c;
            }
            QPushButton:disabled {
                background-color: #bdc3c7;
            }
            QLineEdit {
                padding: 6px;
                border: 1px solid #bdc3c7;
                border-radius: 3px;
                background-color: white;
            }
            QLineEdit:focus {
                border: 2px solid #3498db;
            }
            QTextEdit {
                border: 1px solid #bdc3c7;
                border-radius: 4px;
                padding: 8px;
                background-color: white;
                font-family: 'Consolas', 'Courier New', monospace;
            }
            QTabWidget::pane {
                border: 2px solid #3498db;
                border-radius: 4px;
                background-color: white;
            }
            QTabBar::tab {
                background-color: #ecf0f1;
                padding: 10px 20px;
                margin-right: 2px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }
            QTabBar::tab:selected {
                background-color: #3498db;
                color: white;
            }
            QTabBar::tab:hover {
                background-color: #5dade2;
                color: white;
            }
            QLabel {
                color: #2c3e50;
            }
            QComboBox {
                padding: 6px;
                border: 1px solid #bdc3c7;
                border-radius: 3px;
                background-color: white;
            }
        """)

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(15, 15, 15, 15)

        # Title with better styling
        title = QLabel("⚡ Transformer Performance Analyzer")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("""
            font-size: 24pt; 
            font-weight: bold; 
            color: #2c3e50;
            padding: 15px;
            background-color: white;
            border-radius: 6px;
            border: 2px solid #3498db;
        """)
        main_layout.addWidget(title)

        # Tabs
        self.tabs = QTabWidget()
        self.tabs.addTab(self.create_performance_tab(), "📊 Performance")
        self.tabs.addTab(self.create_oc_sc_tab(), "🔬 OC & SC Tests")
        self.tabs.addTab(self.create_all_day_tab(), "🌞 All-Day Efficiency")
        self.tabs.addTab(self.create_parallel_tab(), "⚡ Parallel Operation")
        self.tabs.addTab(self.create_hardware_tab(), "🔌 Hardware (ESP32)")
        self.tabs.addTab(self.create_hardware_tab(), "🔌 Hardware (ESP32)")
        self.tabs.addTab(self.create_ai_tab(), "🤖 AI Assistant")
        main_layout.addWidget(self.tabs)
        self.setLayout(main_layout)

    # ------------- TAB 1: MAIN PERFORMANCE -------------
    def create_performance_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(12)

        # Input section
        input_box = QGroupBox("⚙️ Input Parameters")
        form = QFormLayout()
        form.setSpacing(10)

        self.v1 = QLineEdit("230")
        self.load_watt = QLineEdit("50")
        self.pf = QLineEdit("1")
        self.r_eq = QLineEdit("2.5")
        self.x_eq = QLineEdit("3.0")
        self.iron_loss = QLineEdit("10")

        # Add placeholders for better UX
        self.v1.setPlaceholderText("e.g., 230")
        self.load_watt.setPlaceholderText("e.g., 50")
        self.pf.setPlaceholderText("0.0 to 1.0")
        self.r_eq.setPlaceholderText("e.g., 2.5")
        self.x_eq.setPlaceholderText("e.g., 3.0")
        self.iron_loss.setPlaceholderText("e.g., 10")

        form.addRow("Primary Voltage V₁ (V):", self.v1)
        form.addRow("Load (Watts):", self.load_watt)
        form.addRow("Power Factor:", self.pf)
        form.addRow("Equivalent Resistance R_eq (Ω):", self.r_eq)
        form.addRow("Equivalent Reactance X_eq (Ω):", self.x_eq)
        form.addRow("Iron Loss (W):", self.iron_loss)

        input_box.setLayout(form)
        layout.addWidget(input_box)

        # Output section
        output_label = QLabel("📄 Results")
        output_label.setStyleSheet("font-size: 12pt; font-weight: bold; color: #2c3e50;")
        layout.addWidget(output_label)

        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setMinimumHeight(200)
        layout.addWidget(self.output)

        # Button section with better organization
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        self.calc_btn = QPushButton("▶ Run Simulation")
        self.calc_btn.clicked.connect(self.calculate_performance)

        self.graph_btn = QPushButton("📈 Show Graphs")
        self.graph_btn.clicked.connect(self.plot_graphs)
        self.graph_btn.setEnabled(False)

        self.history_btn = QPushButton("📜 View History")
        self.history_btn.clicked.connect(self.show_history)
        self.history_btn.setEnabled(False)

        clear_btn = QPushButton("🗑️ Clear History")
        clear_btn.clicked.connect(self.clear_history)
        clear_btn.setStyleSheet("""
            QPushButton {
                background-color: #e74c3c;
            }
            QPushButton:hover {
                background-color: #c0392b;
            }
        """)

        btn_layout.addWidget(self.calc_btn)
        btn_layout.addWidget(self.graph_btn)
        btn_layout.addWidget(self.history_btn)
        btn_layout.addWidget(clear_btn)
        btn_layout.addStretch()

        layout.addLayout(btn_layout)
        tab.setLayout(layout)
        return tab

    def calculate_performance(self):
        """Enhanced calculation with better error handling"""
        try:
            # Input parsing with validation
            V1 = self.parse_float(self.v1.text(), "Primary Voltage", min_val=0.1)
            load = self.parse_float(self.load_watt.text(), "Load", min_val=0)
            pf = self.parse_float(self.pf.text(), "Power Factor", min_val=0.01, max_val=1.0)
            Req = self.parse_float(self.r_eq.text(), "Equivalent Resistance", min_val=0)
            Xeq = self.parse_float(self.x_eq.text(), "Equivalent Reactance", min_val=0)
            iron_loss = self.parse_float(self.iron_loss.text(), "Iron Loss", min_val=0)

            # Prevent division by zero
            if V1 * pf == 0:
                raise ValueError("V1 × Power Factor cannot be zero")

            # Calculations
            I2 = load / (V1 * pf)
            Z_eq = math.sqrt(Req**2 + Xeq**2)
            V_drop = I2 * Z_eq
            V2 = V1 - V_drop

            if V2 <= 0:
                self.show_error(
                    "Secondary voltage is zero or negative.\n"
                    "Reduce load or increase primary voltage."
                )
                return

            copper_loss = I2**2 * Req
            total_loss = copper_loss + iron_loss

            # Prevent division by zero in efficiency
            total_input = load + total_loss
            efficiency = (load / total_input * 100) if total_input > 0 else 0
            regulation = ((V1 - V2) / V2 * 100) if V2 > 0 else 0

            # Store results
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            result = {
                "time": timestamp,
                "V1": V1,
                "V2": V2,
                "I2": I2,
                "copper_loss": copper_loss,
                "iron_loss": iron_loss,
                "efficiency": efficiency,
                "regulation": regulation,
                "load": load,
                "pf": pf
            }
            self.data_history.append(result)

            # Generate recommendations
            advice = self.generate_recommendations(
                copper_loss, iron_loss, efficiency, regulation, pf
            )

            # Display results with better formatting
            self.output.setHtml(f"""
                <div style='font-family: Consolas, monospace;'>
                    <h3 style='color: #27ae60; border-bottom: 2px solid #27ae60;'>
                        ✅ Calculation Results
                    </h3>
                    <table style='width: 100%; border-collapse: collapse;'>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Secondary Voltage (V₂)</b></td>
                            <td style='padding: 8px; text-align: right;'>{V2:.2f} V</td>
                        </tr>
                        <tr>
                            <td style='padding: 8px;'><b>Secondary Current (I₂)</b></td>
                            <td style='padding: 8px; text-align: right;'>{I2:.3f} A</td>
                        </tr>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Copper Loss</b></td>
                            <td style='padding: 8px; text-align: right;'>{copper_loss:.2f} W</td>
                        </tr>
                        <tr>
                            <td style='padding: 8px;'><b>Iron Loss</b></td>
                            <td style='padding: 8px; text-align: right;'>{iron_loss:.2f} W</td>
                        </tr>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Total Loss</b></td>
                            <td style='padding: 8px; text-align: right;'>{total_loss:.2f} W</td>
                        </tr>
                        <tr>
                            <td style='padding: 8px;'><b>Efficiency</b></td>
                            <td style='padding: 8px; text-align: right; color: #27ae60;'>
                                <b>{efficiency:.2f} %</b>
                            </td>
                        </tr>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Voltage Regulation</b></td>
                            <td style='padding: 8px; text-align: right; color: #e67e22;'>
                                <b>{regulation:.2f} %</b>
                            </td>
                        </tr>
                    </table>

                    <h4 style='color: #3498db; margin-top: 20px; border-bottom: 1px solid #3498db;'>
                        💡 Recommendations
                    </h4>
                    <div style='padding: 10px; background-color: #fff9e6; border-left: 4px solid #f39c12;'>
                        {advice}
                    </div>
                </div>
            """)

            # Enable graph and history buttons
            self.graph_btn.setEnabled(True)
            self.history_btn.setEnabled(True)

        except ValueError as ve:
            self.show_error(f"Input Error: {str(ve)}")
        except Exception as e:
            self.show_error(f"Unexpected error: {str(e)}")

    def parse_float(self, text, field_name, min_val=None, max_val=None):
        """Helper function to parse and validate float inputs"""
        try:
            value = float(text.strip())
            if min_val is not None and value < min_val:
                raise ValueError(f"{field_name} must be >= {min_val}")
            if max_val is not None and value > max_val:
                raise ValueError(f"{field_name} must be <= {max_val}")
            return value
        except ValueError as e:
            if "could not convert" in str(e):
                raise ValueError(f"{field_name} must be a valid number")
            raise

    def generate_recommendations(self, cu_loss, fe_loss, eff, reg, pf):
        """Generate intelligent recommendations based on parameters"""
        recommendations = []

        if cu_loss > fe_loss * 1.5:
            recommendations.append(
                "⚠️ <b>High Copper Loss:</b> Consider reducing load or using "
                "conductors with larger cross-sectional area."
            )

        if fe_loss > cu_loss * 1.5:
            recommendations.append(
                "⚠️ <b>High Iron Loss:</b> Minimize no-load operation time or "
                "use better core material (e.g., CRGO steel)."
            )

        if eff < 80:
            recommendations.append(
                "❌ <b>Low Efficiency:</b> Transformer is operating far from rated "
                "load. Consider operating closer to rated capacity."
            )
        elif eff >= 95:
            recommendations.append(
                "✅ <b>Excellent Efficiency:</b> Transformer is operating optimally!"
            )

        if reg > 8:
            recommendations.append(
                "⚠️ <b>High Voltage Regulation:</b> Significant voltage drop under load. "
                "Consider improving power factor or reducing load."
            )

        if pf < 0.85:
            recommendations.append(
                "⚠️ <b>Low Power Factor:</b> Install power factor correction capacitors "
                "to improve efficiency and reduce losses."
            )

        if not recommendations:
            recommendations.append(
                "✅ <b>All parameters within acceptable range.</b> Transformer is "
                "operating under good conditions."
            )

        return "<br>".join(recommendations)

    def show_error(self, message):
        """Display error messages in a user-friendly way"""
        self.output.setHtml(f"""
            <div style='font-family: Arial; color: #c0392b; padding: 15px; 
                        background-color: #fadbd8; border-left: 4px solid #e74c3c;'>
                <h3 style='margin-top: 0;'>❌ Error</h3>
                <p>{message}</p>
            </div>
        """)

    def clear_history(self):
        """Clear all stored history data"""
        reply = QMessageBox.question(
            self, 'Clear History',
            "Are you sure you want to clear all history data?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.data_history.clear()
            self.all_day_history.clear()
            self.graph_btn.setEnabled(False)
            self.history_btn.setEnabled(False)
            self.output.setText("✅ History cleared successfully.")

    def plot_graphs(self):
        """Enhanced plotting with proper memory management"""
        if not self.data_history:
            self.show_error("No history data available to plot!")
            return

        # Clean up previous figures to prevent memory leaks
        self.cleanup_figures()

        runs = list(range(1, len(self.data_history) + 1))
        eff = [d["efficiency"] for d in self.data_history]
        reg = [d["regulation"] for d in self.data_history]
        loads = [d["load"] for d in self.data_history]
        cu_loss = [d["copper_loss"] for d in self.data_history]
        fe_loss = [d["iron_loss"] for d in self.data_history]

        # Create figure with subplots
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(12, 9))
        fig.suptitle('Transformer Performance Analysis', fontsize=16, fontweight='bold')
        self.current_figures.append(fig)

        # Plot 1: Efficiency vs Run
        ax1.plot(runs, eff, marker='o', linewidth=2, markersize=6, color='#27ae60')
        ax1.set_title('Efficiency History', fontweight='bold')
        ax1.set_xlabel('Run Number')
        ax1.set_ylabel('Efficiency (%)')
        ax1.grid(True, alpha=0.3)
        ax1.axhline(y=90, color='r', linestyle='--', alpha=0.5, label='Target: 90%')
        ax1.legend()

        # Plot 2: Voltage Regulation vs Run
        ax2.plot(runs, reg, marker='s', linewidth=2, markersize=6, color='#e74c3c')
        ax2.set_title('Voltage Regulation History', fontweight='bold')
        ax2.set_xlabel('Run Number')
        ax2.set_ylabel('Regulation (%)')
        ax2.grid(True, alpha=0.3)
        ax2.axhline(y=5, color='g', linestyle='--', alpha=0.5, label='Target: <5%')
        ax2.legend()

        # Plot 3: Efficiency vs Load
        ax3.scatter(loads, eff, s=100, alpha=0.6, color='#3498db')
        ax3.set_title('Efficiency vs Load', fontweight='bold')
        ax3.set_xlabel('Load (W)')
        ax3.set_ylabel('Efficiency (%)')
        ax3.grid(True, alpha=0.3)

        # Plot 4: Loss Comparison
        ax4.plot(runs, cu_loss, marker='o', label='Copper Loss', linewidth=2, color='#e67e22')
        ax4.plot(runs, fe_loss, marker='s', label='Iron Loss', linewidth=2, color='#9b59b6')
        ax4.set_title('Loss Analysis', fontweight='bold')
        ax4.set_xlabel('Run Number')
        ax4.set_ylabel('Loss (W)')
        ax4.legend()
        ax4.grid(True, alpha=0.3)

        plt.tight_layout()
        plt.show(block=False)

    def cleanup_figures(self):
        """Properly close matplotlib figures to prevent memory leaks"""
        for fig in self.current_figures:
            plt.close(fig)
        self.current_figures.clear()
        gc.collect()

    def show_history(self):
        """Display history in formatted table"""
        if not self.data_history:
            self.output.setText("No history available.")
            return

        html = """
        <div style='font-family: Consolas, monospace;'>
            <h3 style='color: #2c3e50; border-bottom: 2px solid #3498db;'>
                📜 Simulation History
            </h3>
            <table style='width: 100%; border-collapse: collapse; font-size: 9pt;'>
                <tr style='background-color: #3498db; color: white;'>
                    <th style='padding: 8px; border: 1px solid #ddd;'>Run</th>
                    <th style='padding: 8px; border: 1px solid #ddd;'>Time</th>
                    <th style='padding: 8px; border: 1px solid #ddd;'>Load (W)</th>
                    <th style='padding: 8px; border: 1px solid #ddd;'>V₂ (V)</th>
                    <th style='padding: 8px; border: 1px solid #ddd;'>I₂ (A)</th>
                    <th style='padding: 8px; border: 1px solid #ddd;'>Eff (%)</th>
                    <th style='padding: 8px; border: 1px solid #ddd;'>Reg (%)</th>
                </tr>
        """

        for idx, d in enumerate(self.data_history, start=1):
            bg_color = '#ecf0f1' if idx % 2 == 0 else 'white'
            html += f"""
                <tr style='background-color: {bg_color};'>
                    <td style='padding: 6px; border: 1px solid #ddd; text-align: center;'>{idx}</td>
                    <td style='padding: 6px; border: 1px solid #ddd;'>{d['time']}</td>
                    <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{d['load']:.1f}</td>
                    <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{d['V2']:.2f}</td>
                    <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{d['I2']:.3f}</td>
                    <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{d['efficiency']:.2f}</td>
                    <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{d['regulation']:.2f}</td>
                </tr>
            """

        html += "</table></div>"
        self.output.setHtml(html)

    # ------------- TAB 2: OC & SC TESTS -------------
    def create_oc_sc_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(12)

        # OC Test
        oc_box = QGroupBox("🔓 Open Circuit Test Parameters")
        oc_form = QFormLayout()
        oc_form.setSpacing(10)

        self.oc_V = QLineEdit("230")
        self.oc_I = QLineEdit("1.0")
        self.oc_P = QLineEdit("80")

        self.oc_V.setPlaceholderText("e.g., 230")
        self.oc_I.setPlaceholderText("e.g., 1.0")
        self.oc_P.setPlaceholderText("e.g., 80")

        oc_form.addRow("OC Voltage (V_oc):", self.oc_V)
        oc_form.addRow("OC Current (I_oc):", self.oc_I)
        oc_form.addRow("OC Power (P_oc in W):", self.oc_P)
        oc_box.setLayout(oc_form)

        # SC Test
        sc_box = QGroupBox("🔒 Short Circuit Test Parameters")
        sc_form = QFormLayout()
        sc_form.setSpacing(10)

        self.sc_V = QLineEdit("40")
        self.sc_I = QLineEdit("5.0")
        self.sc_P = QLineEdit("120")

        self.sc_V.setPlaceholderText("e.g., 40")
        self.sc_I.setPlaceholderText("e.g., 5.0")
        self.sc_P.setPlaceholderText("e.g., 120")

        sc_form.addRow("SC Voltage (V_sc):", self.sc_V)
        sc_form.addRow("SC Current (I_sc):", self.sc_I)
        sc_form.addRow("SC Power (P_sc in W):", self.sc_P)
        sc_box.setLayout(sc_form)

        # Output
        self.oc_sc_output = QTextEdit()
        self.oc_sc_output.setReadOnly(True)
        self.oc_sc_output.setMinimumHeight(200)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        calc_btn = QPushButton("🔬 Calculate Parameters")
        calc_btn.clicked.connect(self.calculate_oc_sc)

        vect_btn = QPushButton("📐 Vector Diagram")
        vect_btn.clicked.connect(self.plot_vector_diagram)

        btn_layout.addWidget(calc_btn)
        btn_layout.addWidget(vect_btn)
        btn_layout.addStretch()

        layout.addWidget(oc_box)
        layout.addWidget(sc_box)
        layout.addLayout(btn_layout)
        layout.addWidget(self.oc_sc_output)

        tab.setLayout(layout)
        return tab

    def calculate_oc_sc(self):
        """Enhanced OC/SC calculation with error handling"""
        try:
            Voc = self.parse_float(self.oc_V.text(), "OC Voltage", min_val=0.1)
            Ioc = self.parse_float(self.oc_I.text(), "OC Current", min_val=0.001)
            Poc = self.parse_float(self.oc_P.text(), "OC Power", min_val=0.1)

            Vsc = self.parse_float(self.sc_V.text(), "SC Voltage", min_val=0.1)
            Isc = self.parse_float(self.sc_I.text(), "SC Current", min_val=0.001)
            Psc = self.parse_float(self.sc_P.text(), "SC Power", min_val=0.1)

            # OC: core loss components
            ROC = (Voc**2) / Poc
            IOC_pf = Poc / (Voc * Ioc)

            if IOC_pf > 1:
                raise ValueError("OC power factor cannot exceed 1. Check your input values.")

            sin_phi_oc = math.sqrt(1 - IOC_pf**2) if IOC_pf <= 1 else 0
            XOC = Voc / (Ioc * sin_phi_oc) if sin_phi_oc > 0 else float('inf')

            # SC: equivalent series components
            ZSC = Vsc / Isc
            RSC = Psc / (Isc**2)

            if ZSC**2 < RSC**2:
                raise ValueError("SC impedance calculation error. Check SC test values.")

            XSC = math.sqrt(ZSC**2 - RSC**2)

            self.oc_sc_output.setHtml(f"""
                <div style='font-family: Consolas, monospace;'>
                    <h3 style='color: #27ae60; border-bottom: 2px solid #27ae60;'>
                        ✅ Test Results
                    </h3>

                    <h4 style='color: #3498db;'>🔓 Open Circuit Test</h4>
                    <table style='width: 100%; border-collapse: collapse;'>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Core Loss Resistance (R₀)</b></td>
                            <td style='padding: 8px; text-align: right;'>{ROC:.2f} Ω</td>
                        </tr>
                        <tr>
                            <td style='padding: 8px;'><b>Magnetizing Reactance (X₀)</b></td>
                            <td style='padding: 8px; text-align: right;'>{XOC:.2f} Ω</td>
                        </tr>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Power Factor</b></td>
                            <td style='padding: 8px; text-align: right;'>{IOC_pf:.4f}</td>
                        </tr>
                    </table>

                    <h4 style='color: #e67e22; margin-top: 20px;'>🔒 Short Circuit Test</h4>
                    <table style='width: 100%; border-collapse: collapse;'>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Equivalent Impedance (Z_eq)</b></td>
                            <td style='padding: 8px; text-align: right;'>{ZSC:.2f} Ω</td>
                        </tr>
                        <tr>
                            <td style='padding: 8px;'><b>Equivalent Resistance (R_eq)</b></td>
                            <td style='padding: 8px; text-align: right;'>{RSC:.2f} Ω</td>
                        </tr>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Equivalent Reactance (X_eq)</b></td>
                            <td style='padding: 8px; text-align: right;'>{XSC:.2f} Ω</td>
                        </tr>
                    </table>

                    <div style='margin-top: 15px; padding: 10px; background-color: #e8f8f5; 
                                border-left: 4px solid #1abc9c;'>
                        <b>💡 Note:</b> Use R_eq and X_eq values in the Performance tab for accurate simulations.
                    </div>
                </div>
            """)

        except ValueError as ve:
            self.oc_sc_output.setHtml(f"""
                <div style='color: #c0392b; padding: 15px; background-color: #fadbd8; 
                            border-left: 4px solid #e74c3c;'>
                    <h3 style='margin-top: 0;'>❌ Error</h3>
                    <p>{str(ve)}</p>
                </div>
            """)
        except Exception as e:
            self.oc_sc_output.setHtml(f"""
                <div style='color: #c0392b; padding: 15px; background-color: #fadbd8; 
                            border-left: 4px solid #e74c3c;'>
                    <h3 style='margin-top: 0;'>❌ Unexpected Error</h3>
                    <p>{str(e)}</p>
                </div>
            """)

    def plot_vector_diagram(self):
        """Enhanced vector diagram plotting"""
        try:
            V1 = float(self.v1.text())
            load = float(self.load_watt.text())
            pf = float(self.pf.text())
            Req = float(self.r_eq.text())
            Xeq = float(self.x_eq.text())

            if V1 * pf == 0:
                raise ValueError("V1 × Power Factor cannot be zero")

            I2 = load / (V1 * pf)
            angle_phi = math.acos(pf)  # lagging
            I_complex = I2 * (math.cos(-angle_phi) + 1j * math.sin(-angle_phi))
            Z_eq = Req + 1j * Xeq
            V_drop = I_complex * Z_eq
            V1_vec = V1 + 0j
            V2_vec = V1_vec - V_drop

            # Clean up previous figures
            self.cleanup_figures()

            fig, ax = plt.subplots(figsize=(10, 8))
            self.current_figures.append(fig)

            ax.axhline(0, color='black', linewidth=0.5)
            ax.axvline(0, color='black', linewidth=0.5)

            # V1
            ax.arrow(0, 0, V1_vec.real, V1_vec.imag, head_width=8, 
                    length_includes_head=True, color='#3498db', linewidth=2.5, label='V₁')

            # V2
            ax.arrow(0, 0, V2_vec.real, V2_vec.imag, head_width=8,
                    length_includes_head=True, color='#27ae60', linewidth=2.5, label='V₂')

            # I*Z drop from V2 to V1
            ax.arrow(V2_vec.real, V2_vec.imag, V_drop.real, V_drop.imag, 
                    head_width=8, length_includes_head=True, color='#e74c3c', 
                    linewidth=2.5, label='I·Z_drop')

            # Labels with better positioning
            ax.text(V1_vec.real + 10, V1_vec.imag + 5, "V₁", fontsize=12, fontweight='bold', color='#3498db')
            ax.text(V2_vec.real + 10, V2_vec.imag - 10, "V₂", fontsize=12, fontweight='bold', color='#27ae60')
            ax.text((V1_vec.real + V2_vec.real)/2, (V1_vec.imag + V2_vec.imag)/2 + 10, 
                   "I·Z", fontsize=11, fontweight='bold', color='#e74c3c')

            ax.set_title("Phasor Diagram - Transformer Voltage Relationships", 
                        fontsize=14, fontweight='bold')
            ax.set_xlabel("Real Axis (V)", fontsize=11)
            ax.set_ylabel("Imaginary Axis (V)", fontsize=11)
            ax.grid(True, alpha=0.3)
            ax.legend(fontsize=10, loc='upper right')
            ax.axis('equal')

            plt.tight_layout()
            plt.show(block=False)

        except ValueError as ve:
            self.oc_sc_output.setText(f"Error in vector diagram: {str(ve)}")
        except Exception as e:
            self.oc_sc_output.setText(f"Error drawing vector diagram: {str(e)}")

    # ------------- TAB 3: ALL-DAY EFFICIENCY -------------
    def create_all_day_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(12)

        desc = QLabel(
            "📅 All-Day Efficiency considers varying load conditions over 24 hours. "
            "Enter iron loss (constant) and three load levels with their durations."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("padding: 10px; background-color: #e8f8f5; border-radius: 4px;")
        layout.addWidget(desc)

        group = QGroupBox("⚙️ Input Parameters")
        form = QFormLayout()
        form.setSpacing(10)

        self.ad_iron = QLineEdit("80")
        self.ad_full_load_cu = QLineEdit("120")

        self.ad_P1 = QLineEdit("0.5")
        self.ad_h1 = QLineEdit("8")
        self.ad_P2 = QLineEdit("1.0")
        self.ad_h2 = QLineEdit("10")
        self.ad_P3 = QLineEdit("0.25")
        self.ad_h3 = QLineEdit("6")

        # Placeholders
        self.ad_iron.setPlaceholderText("e.g., 80")
        self.ad_full_load_cu.setPlaceholderText("e.g., 120")
        self.ad_P1.setPlaceholderText("0.0 to 1.0")
        self.ad_h1.setPlaceholderText("hours")

        form.addRow("Iron Loss (W):", self.ad_iron)
        form.addRow("Full-Load Copper Loss (W):", self.ad_full_load_cu)
        form.addRow("─" * 40, QLabel())  # Separator
        form.addRow("<b>Load Period 1</b>", QLabel())
        form.addRow("  Load (pu of FL):", self.ad_P1)
        form.addRow("  Duration (hours):", self.ad_h1)
        form.addRow("─" * 40, QLabel())
        form.addRow("<b>Load Period 2</b>", QLabel())
        form.addRow("  Load (pu of FL):", self.ad_P2)
        form.addRow("  Duration (hours):", self.ad_h2)
        form.addRow("─" * 40, QLabel())
        form.addRow("<b>Load Period 3</b>", QLabel())
        form.addRow("  Load (pu of FL):", self.ad_P3)
        form.addRow("  Duration (hours):", self.ad_h3)

        group.setLayout(form)
        layout.addWidget(group)

        self.all_day_output = QTextEdit()
        self.all_day_output.setReadOnly(True)
        self.all_day_output.setMinimumHeight(150)
        layout.addWidget(self.all_day_output)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        ad_btn = QPushButton("📊 Calculate All-Day Efficiency")
        ad_btn.clicked.connect(self.calculate_all_day_efficiency)

        ad_graph_btn = QPushButton("📈 Show Loss Graph")
        ad_graph_btn.clicked.connect(self.plot_all_day_graph)

        btn_layout.addWidget(ad_btn)
        btn_layout.addWidget(ad_graph_btn)
        btn_layout.addStretch()

        layout.addLayout(btn_layout)
        tab.setLayout(layout)
        return tab

    def calculate_all_day_efficiency(self):
        """Enhanced all-day efficiency calculation"""
        try:
            iron = self.parse_float(self.ad_iron.text(), "Iron Loss", min_val=0)
            Pcufl = self.parse_float(self.ad_full_load_cu.text(), "Full-Load Copper Loss", min_val=0)

            P1 = self.parse_float(self.ad_P1.text(), "Load 1", min_val=0, max_val=2.0)
            h1 = self.parse_float(self.ad_h1.text(), "Hours 1", min_val=0)

            P2 = self.parse_float(self.ad_P2.text(), "Load 2", min_val=0, max_val=2.0)
            h2 = self.parse_float(self.ad_h2.text(), "Hours 2", min_val=0)

            P3 = self.parse_float(self.ad_P3.text(), "Load 3", min_val=0, max_val=2.0)
            h3 = self.parse_float(self.ad_h3.text(), "Hours 3", min_val=0)

            # Validate total hours
            total_hours = h1 + h2 + h3
            if total_hours > 24:
                raise ValueError(f"Total hours ({total_hours:.1f}) exceeds 24 hours")

            # Copper loss ~ (fraction of full-load)^2 * full-load copper loss
            cu1 = (P1**2) * Pcufl
            cu2 = (P2**2) * Pcufl
            cu3 = (P3**2) * Pcufl

            # Output energy (in pu·hours)
            kW1, kW2, kW3 = P1, P2, P3
            output_kWh = kW1 * h1 + kW2 * h2 + kW3 * h3

            # Loss energy
            iron_loss_kWh = (iron * 24) / 1000.0
            cu_loss_kWh = (cu1 * h1 + cu2 * h2 + cu3 * h3) / 1000.0
            total_loss_kWh = iron_loss_kWh + cu_loss_kWh

            # All-day efficiency
            all_day_eff = (output_kWh / (output_kWh + total_loss_kWh)) * 100 if (output_kWh + total_loss_kWh) > 0 else 0

            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.all_day_history.append({
                'time': timestamp,
                'efficiency': all_day_eff,
                'output': output_kWh,
                'iron_loss': iron_loss_kWh,
                'cu_loss': cu_loss_kWh,
                'total_loss': total_loss_kWh
            })

            self.all_day_output.setHtml(f"""
                <div style='font-family: Consolas, monospace;'>
                    <h3 style='color: #27ae60; border-bottom: 2px solid #27ae60;'>
                        ✅ All-Day Efficiency Results
                    </h3>

                    <table style='width: 100%; border-collapse: collapse;'>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Output Energy</b></td>
                            <td style='padding: 8px; text-align: right;'>{output_kWh:.2f} pu·h</td>
                        </tr>
                        <tr>
                            <td style='padding: 8px;'><b>Iron Loss Energy (24h)</b></td>
                            <td style='padding: 8px; text-align: right;'>{iron_loss_kWh:.2f} kWh</td>
                        </tr>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Copper Loss Energy</b></td>
                            <td style='padding: 8px; text-align: right;'>{cu_loss_kWh:.2f} kWh</td>
                        </tr>
                        <tr>
                            <td style='padding: 8px;'><b>Total Loss Energy</b></td>
                            <td style='padding: 8px; text-align: right;'>{total_loss_kWh:.2f} kWh</td>
                        </tr>
                        <tr style='background-color: #d5f4e6;'>
                            <td style='padding: 8px;'><b>All-Day Efficiency</b></td>
                            <td style='padding: 8px; text-align: right; color: #27ae60;'>
                                <b>{all_day_eff:.2f} %</b>
                            </td>
                        </tr>
                    </table>

                    <h4 style='color: #3498db; margin-top: 15px;'>Load Profile Summary</h4>
                    <table style='width: 100%; border-collapse: collapse; font-size: 9pt;'>
                        <tr style='background-color: #3498db; color: white;'>
                            <th style='padding: 6px; border: 1px solid #ddd;'>Period</th>
                            <th style='padding: 6px; border: 1px solid #ddd;'>Load (pu)</th>
                            <th style='padding: 6px; border: 1px solid #ddd;'>Duration (h)</th>
                            <th style='padding: 6px; border: 1px solid #ddd;'>Cu Loss (W)</th>
                        </tr>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 6px; border: 1px solid #ddd; text-align: center;'>1</td>
                            <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{P1:.2f}</td>
                            <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{h1:.1f}</td>
                            <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{cu1:.2f}</td>
                        </tr>
                        <tr>
                            <td style='padding: 6px; border: 1px solid #ddd; text-align: center;'>2</td>
                            <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{P2:.2f}</td>
                            <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{h2:.1f}</td>
                            <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{cu2:.2f}</td>
                        </tr>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 6px; border: 1px solid #ddd; text-align: center;'>3</td>
                            <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{P3:.2f}</td>
                            <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{h3:.1f}</td>
                            <td style='padding: 6px; border: 1px solid #ddd; text-align: right;'>{cu3:.2f}</td>
                        </tr>
                    </table>

                    <div style='margin-top: 15px; padding: 10px; background-color: #fff3cd; 
                                border-left: 4px solid #ffc107;'>
                        <b>💡 Note:</b> Remaining {24 - total_hours:.1f} hours assumed at no-load 
                        (only iron loss).
                    </div>
                </div>
            """)

        except ValueError as ve:
            self.all_day_output.setHtml(f"""
                <div style='color: #c0392b; padding: 15px; background-color: #fadbd8; 
                            border-left: 4px solid #e74c3c;'>
                    <h3 style='margin-top: 0;'>❌ Error</h3>
                    <p>{str(ve)}</p>
                </div>
            """)
        except Exception as e:
            self.all_day_output.setHtml(f"""
                <div style='color: #c0392b; padding: 15px; background-color: #fadbd8; 
                            border-left: 4px solid #e74c3c;'>
                    <h3 style='margin-top: 0;'>❌ Unexpected Error</h3>
                    <p>{str(e)}</p>
                </div>
            """)

    def plot_all_day_graph(self):
        """Enhanced all-day efficiency graph"""
        if not self.all_day_history:
            self.all_day_output.setText("No all-day efficiency history to plot.")
            return

        self.cleanup_figures()

        runs = list(range(1, len(self.all_day_history) + 1))
        effs = [x['efficiency'] for x in self.all_day_history]
        iron_losses = [x['iron_loss'] for x in self.all_day_history]
        cu_losses = [x['cu_loss'] for x in self.all_day_history]

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
        self.current_figures.append(fig)

        # Efficiency history
        ax1.plot(runs, effs, marker='o', linewidth=2, markersize=8, color='#27ae60')
        ax1.set_title('All-Day Efficiency History', fontweight='bold', fontsize=12)
        ax1.set_xlabel('Run Number')
        ax1.set_ylabel('All-Day Efficiency (%)')
        ax1.grid(True, alpha=0.3)
        ax1.axhline(y=90, color='r', linestyle='--', alpha=0.5, label='Target: 90%')
        ax1.legend()

        # Loss comparison
        width = 0.35
        x = runs
        ax2.bar([i - width/2 for i in x], iron_losses, width, label='Iron Loss', color='#9b59b6')
        ax2.bar([i + width/2 for i in x], cu_losses, width, label='Copper Loss', color='#e67e22')
        ax2.set_title('Loss Energy Comparison', fontweight='bold', fontsize=12)
        ax2.set_xlabel('Run Number')
        ax2.set_ylabel('Energy Loss (kWh)')
        ax2.legend()
        ax2.grid(True, alpha=0.3, axis='y')

        plt.tight_layout()
        plt.show(block=False)

    # ------------- TAB 4: PARALLEL OPERATION -------------
    def create_parallel_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(12)

        info = QLabel(
            "⚡ Parallel Operation: Calculate load sharing between two transformers. "
            "Load distribution depends on ratings and impedances."
        )
        info.setWordWrap(True)
        info.setStyleSheet("padding: 10px; background-color: #fff3cd; border-radius: 4px;")
        layout.addWidget(info)

        group = QGroupBox("🔧 Transformer Parameters")
        form = QFormLayout()
        form.setSpacing(10)

        # Transformer 1
        self.kva1 = QLineEdit("100")
        self.r1 = QLineEdit("2.0")
        self.x1 = QLineEdit("4.0")

        # Transformer 2
        self.kva2 = QLineEdit("50")
        self.r2 = QLineEdit("2.5")
        self.x2 = QLineEdit("5.0")

        self.total_load_kW = QLineEdit("120")

        form.addRow("<b>Transformer 1</b>", QLabel())
        form.addRow("  Rating (kVA):", self.kva1)
        form.addRow("  R_eq (Ω):", self.r1)
        form.addRow("  X_eq (Ω):", self.x1)
        form.addRow("─" * 40, QLabel())
        form.addRow("<b>Transformer 2</b>", QLabel())
        form.addRow("  Rating (kVA):", self.kva2)
        form.addRow("  R_eq (Ω):", self.r2)
        form.addRow("  X_eq (Ω):", self.x2)
        form.addRow("─" * 40, QLabel())
        form.addRow("Total Load (kW):", self.total_load_kW)

        group.setLayout(form)
        layout.addWidget(group)

        self.parallel_output = QTextEdit()
        self.parallel_output.setReadOnly(True)
        self.parallel_output.setMinimumHeight(200)
        layout.addWidget(self.parallel_output)

        btn = QPushButton("⚡ Calculate Load Sharing")
        btn.clicked.connect(self.calculate_parallel)
        layout.addWidget(btn)

        tab.setLayout(layout)
        return tab

    def calculate_parallel(self):
        """Enhanced parallel operation calculation"""
        try:
            kVA1 = self.parse_float(self.kva1.text(), "T1 Rating", min_val=0.1)
            kVA2 = self.parse_float(self.kva2.text(), "T2 Rating", min_val=0.1)
            r1 = self.parse_float(self.r1.text(), "T1 Resistance", min_val=0)
            x1 = self.parse_float(self.x1.text(), "T1 Reactance", min_val=0)
            r2 = self.parse_float(self.r2.text(), "T2 Resistance", min_val=0)
            x2 = self.parse_float(self.x2.text(), "T2 Reactance", min_val=0)
            total_load = self.parse_float(self.total_load_kW.text(), "Total Load", min_val=0)

            # Impedance magnitudes
            z1 = math.sqrt(r1**2 + x1**2)
            z2 = math.sqrt(r2**2 + x2**2)

            if z1 == 0 or z2 == 0:
                raise ValueError("Impedances cannot be zero")

            # Load sharing inversely proportional to impedance (simplified)
            ratio1 = kVA1 / z1
            ratio2 = kVA2 / z2
            total_ratio = ratio1 + ratio2

            S1 = (ratio1 / total_ratio) * total_load
            S2 = (ratio2 / total_ratio) * total_load

            # Check overloading
            overload1 = (S1 / kVA1) * 100
            overload2 = (S2 / kVA2) * 100

            warning = ""
            if overload1 > 100:
                warning += f"⚠️ <b>Warning:</b> Transformer 1 is overloaded ({overload1:.1f}%)!<br>"
            if overload2 > 100:
                warning += f"⚠️ <b>Warning:</b> Transformer 2 is overloaded ({overload2:.1f}%)!<br>"

            if not warning:
                warning = "✅ Both transformers operating within rated capacity."

            self.parallel_output.setHtml(f"""
                <div style='font-family: Consolas, monospace;'>
                    <h3 style='color: #27ae60; border-bottom: 2px solid #27ae60;'>
                        ⚡ Load Sharing Analysis
                    </h3>

                    <h4 style='color: #3498db;'>Transformer 1</h4>
                    <table style='width: 100%; border-collapse: collapse;'>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Rating</b></td>
                            <td style='padding: 8px; text-align: right;'>{kVA1:.1f} kVA</td>
                        </tr>
                        <tr>
                            <td style='padding: 8px;'><b>Impedance</b></td>
                            <td style='padding: 8px; text-align: right;'>{z1:.2f} Ω</td>
                        </tr>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Estimated Load</b></td>
                            <td style='padding: 8px; text-align: right;'><b>{S1:.2f} kW</b></td>
                        </tr>
                        <tr>
                            <td style='padding: 8px;'><b>Load Percentage</b></td>
                            <td style='padding: 8px; text-align: right;'>{(S1/total_load)*100:.1f}%</td>
                        </tr>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Loading vs Rating</b></td>
                            <td style='padding: 8px; text-align: right;'>{overload1:.1f}%</td>
                        </tr>
                    </table>

                    <h4 style='color: #e67e22; margin-top: 15px;'>Transformer 2</h4>
                    <table style='width: 100%; border-collapse: collapse;'>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Rating</b></td>
                            <td style='padding: 8px; text-align: right;'>{kVA2:.1f} kVA</td>
                        </tr>
                        <tr>
                            <td style='padding: 8px;'><b>Impedance</b></td>
                            <td style='padding: 8px; text-align: right;'>{z2:.2f} Ω</td>
                        </tr>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Estimated Load</b></td>
                            <td style='padding: 8px; text-align: right;'><b>{S2:.2f} kW</b></td>
                        </tr>
                        <tr>
                            <td style='padding: 8px;'><b>Load Percentage</b></td>
                            <td style='padding: 8px; text-align: right;'>{(S2/total_load)*100:.1f}%</td>
                        </tr>
                        <tr style='background-color: #ecf0f1;'>
                            <td style='padding: 8px;'><b>Loading vs Rating</b></td>
                            <td style='padding: 8px; text-align: right;'>{overload2:.1f}%</td>
                        </tr>
                    </table>

                    <div style='margin-top: 15px; padding: 10px; background-color: #e8f8f5; 
                                border-left: 4px solid #1abc9c;'>
                        <b>Total Load:</b> {total_load:.2f} kW<br>
                        <b>Combined Rating:</b> {kVA1 + kVA2:.1f} kVA
                    </div>

                    <div style='margin-top: 10px; padding: 10px; background-color: #fff3cd; 
                                border-left: 4px solid #ffc107;'>
                        {warning}
                    </div>
                </div>
            """)

        except ValueError as ve:
            self.parallel_output.setHtml(f"""
                <div style='color: #c0392b; padding: 15px; background-color: #fadbd8; 
                            border-left: 4px solid #e74c3c;'>
                    <h3 style='margin-top: 0;'>❌ Error</h3>
                    <p>{str(ve)}</p>
                </div>
            """)
        except Exception as e:
            self.parallel_output.setHtml(f"""
                <div style='color: #c0392b; padding: 15px; background-color: #fadbd8; 
                            border-left: 4px solid #e74c3c;'>
                    <h3 style='margin-top: 0;'>❌ Unexpected Error</h3>
                    <p>{str(e)}</p>
                </div>
            """)

    # ------------- TAB 5: HARDWARE / ESP32 -------------
    def create_hardware_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(12)

        if not HAS_SERIAL:
            warning = QLabel(
                "⚠️ PySerial library not installed. Hardware features disabled.\n"
                "Install with: pip install pyserial"
            )
            warning.setStyleSheet("""
                padding: 15px; 
                background-color: #fadbd8; 
                border-left: 4px solid #e74c3c;
                color: #c0392b;
                font-weight: bold;
            """)
            layout.addWidget(warning)
        else:
            info = QLabel(
                "🔌 Hardware Mode: Connect ESP32/Arduino sending 'V,I,P' format\n"
                "Example: 230.0,5.2,1196.0 (Voltage, Current, Power)"
            )
            info.setWordWrap(True)
            info.setStyleSheet("padding: 10px; background-color: #e8f8f5; border-radius: 4px;")
            layout.addWidget(info)

            # Port selection
            port_layout = QHBoxLayout()
            port_layout.setSpacing(10)

            port_layout.addWidget(QLabel("Serial Port:"))

            self.port_combo = QComboBox()
            self.port_combo.setMinimumWidth(200)
            port_layout.addWidget(self.port_combo)

            refresh_btn = QPushButton("🔄 Refresh")
            refresh_btn.clicked.connect(self.refresh_ports)
            port_layout.addWidget(refresh_btn)

            self.connect_btn = QPushButton("🔌 Connect")
            self.connect_btn.clicked.connect(self.connect_serial)
            port_layout.addWidget(self.connect_btn)

            self.disconnect_btn = QPushButton("❌ Disconnect")
            self.disconnect_btn.clicked.connect(self.disconnect_serial)
            self.disconnect_btn.setEnabled(False)
            self.disconnect_btn.setStyleSheet("""
                QPushButton {
                    background-color: #e74c3c;
                }
                QPushButton:hover {
                    background-color: #c0392b;
                }
            """)
            port_layout.addWidget(self.disconnect_btn)

            port_layout.addStretch()
            layout.addLayout(port_layout)

            # Reading controls
            read_layout = QHBoxLayout()
            read_layout.setSpacing(10)

            self.read_btn = QPushButton("📊 Read Once")
            self.read_btn.clicked.connect(self.read_from_hardware)
            self.read_btn.setEnabled(False)
            read_layout.addWidget(self.read_btn)

            self.continuous_btn = QPushButton("▶ Start Continuous")
            self.continuous_btn.clicked.connect(self.start_continuous_read)
            self.continuous_btn.setEnabled(False)
            read_layout.addWidget(self.continuous_btn)

            self.stop_btn = QPushButton("⏹ Stop")
            self.stop_btn.clicked.connect(self.stop_continuous_read)
            self.stop_btn.setEnabled(False)
            self.stop_btn.setStyleSheet("""
                QPushButton {
                    background-color: #e67e22;
                }
                QPushButton:hover {
                    background-color: #d35400;
                }
            """)
            read_layout.addWidget(self.stop_btn)

            read_layout.addStretch()
            layout.addLayout(read_layout)

            # Output
            self.hw_output = QTextEdit()
            self.hw_output.setReadOnly(True)
            self.hw_output.setMinimumHeight(300)
            layout.addWidget(self.hw_output)

            # Timer for continuous reading
            self.read_timer = QTimer()
            self.read_timer.timeout.connect(self.read_from_hardware)

            # Auto-refresh ports on tab creation
            QTimer.singleShot(100, self.refresh_ports)

        tab.setLayout(layout)
        return tab

    def refresh_ports(self):
        """Refresh available serial ports"""
        if not HAS_SERIAL:
            return

        self.port_combo.clear()
        try:
            ports = list_ports.comports()
            for port in ports:
                self.port_combo.addItem(f"{port.device} - {port.description}")

            if not ports:
                self.hw_output.setHtml("""
                    <div style='color: #e67e22; padding: 10px; background-color: #fff3cd;'>
                        ⚠️ No serial ports found. Check device connection.
                    </div>
                """)
        except Exception as e:
            self.hw_output.setText(f"Error listing ports: {e}")

    def connect_serial(self):
        """Connect to selected serial port"""
        if not HAS_SERIAL:
            return

        port_text = self.port_combo.currentText()
        if not port_text:
            self.hw_output.setText("⚠️ Please select a port first.")
            return

        # Extract just the device name (before ' - ')
        port = port_text.split(' - ')[0]

        try:
            self.serial_conn = serial.Serial(port, 9600, timeout=1)
            self.hw_output.setHtml(f"""
                <div style='color: #27ae60; padding: 10px; background-color: #d5f4e6;'>
                    ✅ Connected to {port}
                </div>
            """)

            # Enable/disable buttons
            self.connect_btn.setEnabled(False)
            self.disconnect_btn.setEnabled(True)
            self.read_btn.setEnabled(True)
            self.continuous_btn.setEnabled(True)

        except Exception as e:
            self.hw_output.setHtml(f"""
                <div style='color: #c0392b; padding: 10px; background-color: #fadbd8;'>
                    ❌ Connection failed: {str(e)}
                </div>
            """)

    def disconnect_serial(self):
        """Disconnect from serial port"""
        if self.serial_conn and self.serial_conn.is_open:
            self.stop_continuous_read()
            self.serial_conn.close()
            self.serial_conn = None

            self.hw_output.setHtml("""
                <div style='color: #3498db; padding: 10px; background-color: #d6eaf8;'>
                    🔌 Disconnected from serial port
                </div>
            """)

            # Enable/disable buttons
            self.connect_btn.setEnabled(True)
            self.disconnect_btn.setEnabled(False)
            self.read_btn.setEnabled(False)
            self.continuous_btn.setEnabled(False)
            self.stop_btn.setEnabled(False)

    def read_from_hardware(self):
        """Read once from hardware and analyze"""
        if not self.serial_conn or not self.serial_conn.is_open:
            self.hw_output.setText("❌ Serial connection not open.")
            return

        try:
            line = self.serial_conn.readline().decode('utf-8').strip()
            if line:
                parts = line.split(',')
                if len(parts) >= 3:
                    V = float(parts[0])
                    I = float(parts[1])
                    P = float(parts[2])

                    # Calculate power factor
                    apparent_power = V * I
                    pf = P / apparent_power if apparent_power > 0 else 0
                    pf = min(pf, 1.0)  # Cap at 1.0

                    # Timestamp
                    timestamp = datetime.now().strftime("%H:%M:%S")

                    self.hw_output.setHtml(f"""
                        <div style='font-family: Consolas, monospace;'>
                            <h3 style='color: #27ae60; border-bottom: 2px solid #27ae60;'>
                                📊 Hardware Reading [{timestamp}]
                            </h3>
                            <table style='width: 100%; border-collapse: collapse;'>
                                <tr style='background-color: #ecf0f1;'>
                                    <td style='padding: 10px;'><b>Voltage</b></td>
                                    <td style='padding: 10px; text-align: right; font-size: 14pt;'>
                                        <b>{V:.2f} V</b>
                                    </td>
                                </tr>
                                <tr>
                                    <td style='padding: 10px;'><b>Current</b></td>
                                    <td style='padding: 10px; text-align: right; font-size: 14pt;'>
                                        <b>{I:.3f} A</b>
                                    </td>
                                </tr>
                                <tr style='background-color: #ecf0f1;'>
                                    <td style='padding: 10px;'><b>Power</b></td>
                                    <td style='padding: 10px; text-align: right; font-size: 14pt;'>
                                        <b>{P:.2f} W</b>
                                    </td>
                                </tr>
                                <tr>
                                    <td style='padding: 10px;'><b>Apparent Power</b></td>
                                    <td style='padding: 10px; text-align: right;'>{apparent_power:.2f} VA</td>
                                </tr>
                                <tr style='background-color: #ecf0f1;'>
                                    <td style='padding: 10px;'><b>Power Factor</b></td>
                                    <td style='padding: 10px; text-align: right; color: #e67e22;'>
                                        <b>{pf:.3f}</b>
                                    </td>
                                </tr>
                            </table>

                            <div style='margin-top: 15px; padding: 10px; background-color: #e8f8f5; 
                                        border-left: 4px solid #1abc9c;'>
                                <b>💡 Tip:</b> Use these values in the Performance tab for analysis
                            </div>
                        </div>
                    """)
                else:
                    self.hw_output.setText(f"⚠️ Invalid data format: {line}")
            else:
                self.hw_output.setText("⚠️ No data received from hardware.")

        except ValueError as ve:
            self.hw_output.setText(f"❌ Data parsing error: {str(ve)}")
        except Exception as e:
            self.hw_output.setText(f"❌ Error reading hardware: {str(e)}")

    def start_continuous_read(self):
        """Start continuous reading from hardware"""
        if self.serial_conn and self.serial_conn.is_open:
            self.read_timer.start(1000)  # Read every 1 second
            self.continuous_btn.setEnabled(False)
            self.stop_btn.setEnabled(True)
            self.read_btn.setEnabled(False)

    def stop_continuous_read(self):
        """Stop continuous reading"""
        self.read_timer.stop()
        self.continuous_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.read_btn.setEnabled(True)

    def closeEvent(self, event):
        """Clean up when application closes"""
        # Stop any continuous reading
        if hasattr(self, 'read_timer'):
            self.read_timer.stop()

        # Close serial connection
        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.close()

        # Clean up matplotlib figures
        self.cleanup_figures()

        event.accept()

# ============================================================================
# AI ASSISTANT TAB - ADD THESE METHODS TO TransformerApp CLASS
# Add these BEFORE the "def main():" function at the end of your file
# ============================================================================

# ============================================================================
# COMPLETE AI ASSISTANT TAB - REPLACE YOUR create_ai_tab METHOD WITH THIS
# Find line ~1380 where it says "def create_ai_tab(self):"
# DELETE everything until the next "def" and replace with this complete code
# ============================================================================

# ============================================================================
# COMPLETE AI ASSISTANT TAB - REPLACE YOUR create_ai_tab METHOD WITH THIS
# Find line ~1380 where it says "def create_ai_tab(self):"
# DELETE everything until the next "def" and replace with this complete code
# ============================================================================

    def create_ai_tab(self):
        """Create AI Assistant tab with FREE Gemini integration"""
        tab = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(12)

        # Info banner
        info = QLabel(
            "🤖 FREE AI Assistant powered by Google Gemini\n"
            "Ask theory questions or paste transformer word problems - "
            "the AI will extract data and solve step-by-step!"
        )
        info.setWordWrap(True)
        info.setStyleSheet("""
            padding: 12px; 
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                        stop:0 #e8f8f5, stop:1 #d5f4e6);
            border-radius: 6px;
            border: 2px solid #1abc9c;
            font-weight: bold;
            color: #16a085;
        """)
        layout.addWidget(info)

        # Chat history display
        chat_label = QLabel("💬 Chat History")
        chat_label.setStyleSheet("font-size: 11pt; font-weight: bold; color: #2c3e50;")
        layout.addWidget(chat_label)

        self.ai_chat = QTextEdit()
        self.ai_chat.setReadOnly(True)
        self.ai_chat.setMinimumHeight(280)
        self.ai_chat.setStyleSheet("""
            QTextEdit {
                border: 2px solid #3498db;
                border-radius: 6px;
                padding: 10px;
                background-color: white;
                font-family: 'Segoe UI', Arial;
                font-size: 10pt;
            }
        """)

        # Welcome message
        self.ai_chat.setHtml("""
            <div style='text-align: center; padding: 30px; color: #7f8c8d;'>
                <h3>👋 Welcome to AI Assistant</h3>
                <p>Ask any transformer theory question or paste a word problem!</p>
            </div>
        """)
        layout.addWidget(self.ai_chat)

        # Input section
        input_label = QLabel("Your Question:")
        input_label.setStyleSheet("font-size: 10pt; font-weight: bold; color: #2c3e50;")
        layout.addWidget(input_label)

        input_layout = QHBoxLayout()
        input_layout.setSpacing(10)

        self.ai_input = QLineEdit()
        self.ai_input.setPlaceholderText("Ask about transformer theory, losses, efficiency, etc...")
        self.ai_input.returnPressed.connect(self.send_to_ai)
        input_layout.addWidget(self.ai_input)

        send_btn = QPushButton("🚀 Send")
        send_btn.clicked.connect(self.send_to_ai)
        input_layout.addWidget(send_btn)

        layout.addLayout(input_layout)
        layout.addStretch()

        tab.setLayout(layout)
        return tab

    def send_to_ai(self):
        """Send user query to Gemini AI"""
        if not GEMINI_MODEL:
            self.ai_chat.setHtml(self.ai_chat.toHtml() + """
                <div style='background-color: #fadbd8; padding: 10px; 
                            border-radius: 5px; margin: 5px 0; color: #c0392b;'>
                    <b>❌ Error:</b> AI model not configured. Check GEMINI_API_KEY.
                </div>
            """)
            return

        user_message = self.ai_input.text().strip()
        if not user_message:
            return

        # Add user message to chat
        self.ai_chat.setHtml(self.ai_chat.toHtml() + f"""
            <div style='background-color: #d6eaf8; padding: 10px; 
                        border-radius: 5px; margin: 5px 0;'>
                <b>You:</b> {user_message}
            </div>
        """)
        self.ai_input.clear()

        try:
            # Create prompt for transformer analysis
            prompt = (
                f"You are an expert electrical engineering teacher specializing in transformers. "
                f"Answer the following question about transformers with clear, step-by-step explanations:\n\n"
                f"Question: {user_message}\n\n"
                f"Provide formulas, calculations, and practical insights where relevant."
            )

            # Call Gemini API
            response = GEMINI_MODEL.generate_content(prompt)
            ai_response = response.text

            # Add AI response to chat
            self.ai_chat.setHtml(self.ai_chat.toHtml() + f"""
                <div style='background-color: #d5f4e6; padding: 10px; 
                            border-radius: 5px; margin: 5px 0;'>
                    <b>🤖 AI:</b><br>{ai_response}
                </div>
            """)

            # Scroll to bottom
            self.ai_chat.verticalScrollBar().setValue(
                self.ai_chat.verticalScrollBar().maximum()
            )

        except Exception as e:
            self.ai_chat.setHtml(self.ai_chat.toHtml() + f"""
                <div style='background-color: #fadbd8; padding: 10px; 
                            border-radius: 5px; margin: 5px 0; color: #c0392b;'>
                    <b>❌ Error:</b> {str(e)}
                </div>
            """)
     
def main():
    app = QApplication(sys.argv)

    # Set application-wide font
    font = QFont("Segoe UI", 10)
    app.setFont(font)

    window = TransformerApp()
    window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
