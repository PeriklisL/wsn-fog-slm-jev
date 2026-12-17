<?xml version="1.0" encoding="UTF-8"?>
<simconf version="2022112801">
  <simulation>
    <title>Parametric 200x50m Factory (28 Nodes, Cooja MRM)</title>
    <randomseed>101</randomseed>
    <motedelay_us>1000000</motedelay_us>
    <radiomedium>
      org.contikios.mrm.MRM
      <frequency value="2400.0" />
      <tx_power value="0.0" />
      <rx_sensitivity value="-92.5" />
      <bg_noise_mean value="-100.0" />
      <bg_noise_var value="1.5" />
      <snr_threshold value="6.0" />
      <system_gain_mean value="-11.5" />
      <system_gain_var value="1.2" />
      <rt_disallow_direct_path value="false" />
      <rt_ignore_non_direct value="false" />
      <rt_fspl_on_total_length value="true" />
      <rt_max_rays value="2" />
      <rt_max_refractions value="2" />
      <rt_max_reflections value="0" />
      <rt_max_diffractions value="0" />
      <rt_refrac_coefficient value="-8.45" />
      <rt_reflec_coefficient value="-6.5" />
      <obstacle_attenuation value="-18.2" />
      <captureEffect value="true" />
      <obstacles>
        <obst>0.00;0.00;200.00;0.40</obst>
        <obst>0.00;49.60;200.00;0.40</obst>
        <obst>0.00;0.50;0.40;49.00</obst>
        <obst>199.60;0.50;0.40;49.00</obst>
        <obst>0.50;16.00;24.40;0.60</obst>
        <obst>0.50;33.40;24.40;0.60</obst>
        <obst>25.00;16.70;0.60;5.80</obst>
        <obst>25.00;27.50;0.60;5.80</obst>
        <obst>60.00;0.50;0.60;19.40</obst>
        <obst>95.00;0.50;0.60;13.20</obst>
        <obst>130.00;0.50;1.00;19.00</obst>
        <obst>25.70;20.00;4.30;0.60</obst>
        <obst>36.00;20.00;23.90;0.60</obst>
        <obst>60.70;20.00;4.30;0.60</obst>
        <obst>71.00;20.00;30.00;0.60</obst>
        <obst>107.00;20.00;22.90;0.60</obst>
        <obst>131.10;19.60;37.90;1.00</obst>
        <obst>175.00;19.60;24.50;1.00</obst>
        <obst>80.00;30.10;0.60;19.40</obst>
        <obst>148.00;30.50;1.00;19.00</obst>
        <obst>25.70;29.40;4.30;0.60</obst>
        <obst>36.00;29.40;29.00;0.60</obst>
        <obst>71.00;29.40;8.90;0.60</obst>
        <obst>80.70;29.40;20.30;0.60</obst>
        <obst>107.00;29.40;30.00;0.60</obst>
        <obst>143.00;29.40;4.90;0.60</obst>
        <obst>149.10;29.40;19.90;1.00</obst>
        <obst>175.00;29.40;24.50;1.00</obst>
        <obst>80.00;20.70;0.60;2.10</obst>
        <obst>80.00;27.20;0.60;2.10</obst>
        <obst>148.00;20.70;0.80;2.10</obst>
        <obst>148.00;27.20;0.80;2.10</obst>
        <obst>38.00;8.50;8.50;8.50</obst>
        <obst>44.00;33.50;12.00;7.50</obst>
        <obst>154.00;3.50;10.00;4.50</obst>
        <obst>52.00;21.50;3.00;7.00</obst>
      </obstacles>
    </radiomedium>
    <events>
      <logoutput>80000</logoutput>
    </events>
    <motetype>
      org.contikios.cooja.contikimote.ContikiMoteType
      <description>Factory 200x50m CoAP Sensor Node</description>
      <source>[CONFIG_DIR]/sensor-node.c</source>
      <commands>$(MAKE) -j$(CPUS) sensor-node.cooja TARGET=cooja</commands>
      <firmware>[CONFIG_DIR]/build/cooja/sensor-node.cooja</firmware>
      <moteinterface>org.contikios.cooja.interfaces.Position</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.Battery</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiVib</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiMoteID</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiRS232</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiBeeper</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.RimeAddress</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.IPAddress</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiRadio</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiButton</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiPIR</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiClock</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiLED</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiCFS</moteinterface>
      <moteinterface>org.contikios.cooja.contikimote.interfaces.ContikiEEPROM</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.Mote2MoteRelations</moteinterface>
      <moteinterface>org.contikios.cooja.interfaces.MoteAttributes</moteinterface>
      <!-- Node 1: Gateway / DODAG Root (Control Room) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="12.00" y="25.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>1</id></interface_config>
      </mote>
      <!-- Node 2: Spine Relay 1 (W) (Central AGV Corridor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="32.00" y="25.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>2</id></interface_config>
      </mote>
      <!-- Node 3: Spine Relay 2 (MW) (Central AGV Corridor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="68.00" y="25.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>3</id></interface_config>
      </mote>
      <!-- Node 4: Spine Relay 3 (C) (Central AGV Corridor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="104.00" y="25.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>4</id></interface_config>
      </mote>
      <!-- Node 5: Spine Relay 4 (ME) (Central AGV Corridor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="140.00" y="25.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>5</id></interface_config>
      </mote>
      <!-- Node 6: Spine Relay 5 (E) (Central AGV Corridor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="172.00" y="25.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>6</id></interface_config>
      </mote>
      <!-- Node 7: Raw Silo Sensor (Stamping & Raw Mat.) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="12.00" y="7.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>7</id></interface_config>
      </mote>
      <!-- Node 8: Stamping Door Node (Stamping & Raw Mat.) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="33.00" y="15.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>8</id></interface_config>
      </mote>
      <!-- Node 9: Heavy Press B (Stamping (Shadowed)) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="52.00" y="5.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>9</id></interface_config>
      </mote>
      <!-- Node 10: Press Feed Relay (Stamping & Raw Mat.) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="33.00" y="4.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>10</id></interface_config>
      </mote>
      <!-- Node 11: Welding Door Node (Welding & Paint) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="68.00" y="15.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>11</id></interface_config>
      </mote>
      <!-- Node 12: Robotic Welder A (Welding & Paint) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="76.00" y="5.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>12</id></interface_config>
      </mote>
      <!-- Node 13: Paint Door Node (Welding & Paint) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="104.00" y="15.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>13</id></interface_config>
      </mote>
      <!-- Node 14: Paint Curing Oven (Welding & Paint) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="118.00" y="5.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>14</id></interface_config>
      </mote>
      <!-- Node 15: Cold Airlock Node (Cold Warehouse) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="172.00" y="14.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>15</id></interface_config>
      </mote>
      <!-- Node 16: Cold Rack West (Cold Warehouse) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="142.00" y="13.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>16</id></interface_config>
      </mote>
      <!-- Node 17: Deep Cold Corner NE (Cold Warehouse (181m)) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="192.00" y="5.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>17</id></interface_config>
      </mote>
      <!-- Node 18: Metrology Lab (CNC Machining Hall) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="12.00" y="43.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>18</id></interface_config>
      </mote>
      <!-- Node 19: CNC West Door (CNC Machining Hall) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="33.00" y="35.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>19</id></interface_config>
      </mote>
      <!-- Node 20: 5-Axis CNC Spindle (CNC Hall (Shadowed)) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="50.00" y="45.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>20</id></interface_config>
      </mote>
      <!-- Node 21: CNC East Door (CNC Machining Hall) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="68.00" y="35.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>21</id></interface_config>
      </mote>
      <!-- Node 22: Assembly Line A (Final Assembly) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="104.00" y="36.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>22</id></interface_config>
      </mote>
      <!-- Node 23: Conveyor Motor W (Final Assembly) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="90.00" y="45.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>23</id></interface_config>
      </mote>
      <!-- Node 24: Assembly Line B (Final Assembly) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="140.00" y="36.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>24</id></interface_config>
      </mote>
      <!-- Node 25: Packaging Robot (Final Assembly) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="125.00" y="45.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>25</id></interface_config>
      </mote>
      <!-- Node 26: Boiler Fire-Door (Boiler Plant (Firewall)) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="172.00" y="35.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>26</id></interface_config>
      </mote>
      <!-- Node 27: Steam Turbine (Boiler Plant (Firewall)) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="158.00" y="45.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>27</id></interface_config>
      </mote>
      <!-- Node 28: High-Press. Boiler SE (Boiler Plant (183m)) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="194.00" y="46.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>28</id></interface_config>
      </mote>
    </motetype>
  </simulation>
  <plugin>
    org.contikios.cooja.plugins.Visualizer
    <plugin_config>
      <moterelations>true</moterelations>
      <skin>org.contikios.cooja.plugins.skins.IDVisualizerSkin</skin>
      <skin>org.contikios.cooja.plugins.skins.GridVisualizerSkin</skin>
      <skin>org.contikios.cooja.plugins.skins.TrafficVisualizerSkin</skin>
      <skin>org.contikios.mrm.MRMVisualizerSkin</skin>
      <viewport>4.2 0.0 0.0 4.2 25.0 35.0</viewport>
    </plugin_config>
    <bounds x="1" y="1" height="380" width="900" z="3" />
  </plugin>
  <plugin>
    org.contikios.cooja.plugins.LogListener
    <plugin_config>
      <filter>FOG_INPUT</filter>
      <formatted_time />
      <coloring />
    </plugin_config>
    <bounds x="905" y="1" height="380" width="456" z="2" />
  </plugin>
  <plugin>
    org.contikios.mrm.AreaViewer
    <plugin_config>
      <selected mote="1" />
      <controls_visible>true</controls_visible>
      <zoom_x>5.4</zoom_x>
      <zoom_y>5.4</zoom_y>
      <pan_x>3.0</pan_x>
      <pan_y>4.0</pan_y>
      <show_background>true</show_background>
      <show_obstacles>true</show_obstacles>
      <show_channel>true</show_channel>
      <show_radios>true</show_radios>
      <show_arrow>true</show_arrow>
      <background_image>/home/periklis/wsn-fog-slm-jev/wsn/factory_200x50_floorplan.png</background_image>
      <back_start_x>0.0</back_start_x>
      <back_start_y>0.0</back_start_y>
      <back_width>200.0</back_width>
      <back_height>50.0</back_height>
      <resolution>90</resolution>
    </plugin_config>
    <bounds x="1" y="385" height="440" width="1360" z="1" />
  </plugin>
  <plugin>
    org.contikios.cooja.plugins.ScriptRunner
    <plugin_config>
      <scriptfile>[CONFIG_DIR]/simulation_factory.js</scriptfile>
      <active>true</active>
    </plugin_config>
    <bounds x="1" y="830" height="220" width="1360" z="0" />
  </plugin>
</simconf>
