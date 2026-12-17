<?xml version="1.0" encoding="UTF-8"?>
<simconf version="2022112801">
  <simulation>
    <title>1000m2 Small Factory with Concrete Walls and Steel CNC Block (40x25m)</title>
    <randomseed>101</randomseed>
    <motedelay_us>1000000</motedelay_us>
    <radiomedium>
      org.contikios.mrm.MRM
      <frequency value="2400.0" />
      <tx_power value="0.0" />
      <rx_sensitivity value="-93.0" />
      <bg_noise_mean value="-100.0" />
      <bg_noise_var value="1.5" />
      <snr_threshold value="6.0" />
      <system_gain_mean value="-16.5" />
      <system_gain_var value="1.5" />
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
        <obst>0.00;0.00;40.00;0.30</obst>
        <obst>0.00;24.70;40.00;0.30</obst>
        <obst>0.00;0.35;0.30;24.30</obst>
        <obst>39.70;0.35;0.30;24.30</obst>
        <obst>9.80;0.40;0.50;6.90</obst>
        <obst>0.40;9.80;6.90;0.50</obst>
        <obst>10.40;9.80;6.10;0.50</obst>
        <obst>20.50;9.80;6.40;0.50</obst>
        <obst>16.00;2.50;4.50;3.80</obst>
        <obst>0.40;13.80;7.60;0.50</obst>
        <obst>11.50;13.80;9.00;0.50</obst>
        <obst>24.00;13.80;1.90;0.50</obst>
        <obst>13.20;17.00;0.60;7.60</obst>
        <obst>27.00;0.40;0.80;9.40</obst>
        <obst>30.80;9.50;8.80;0.80</obst>
        <obst>26.00;14.70;0.80;9.90</obst>
        <obst>26.00;13.80;7.00;0.80</obst>
        <obst>36.20;13.80;3.40;0.80</obst>
      </obstacles>
    </radiomedium>
    <events>
      <logoutput>40000</logoutput>
    </events>
    <motetype>
      org.contikios.cooja.contikimote.ContikiMoteType
      <description>Factory CoAP Sensor Node</description>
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
      <!-- Node 1: Gateway / Root (Control Room) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="4.50" y="5.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>1</id></interface_config>
      </mote>
      <!-- Node 2: Corridor Relay W (Central Corridor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="9.50" y="11.20" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>2</id></interface_config>
      </mote>
      <!-- Node 3: Corridor Relay M (Central Corridor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="18.50" y="12.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>3</id></interface_config>
      </mote>
      <!-- Node 4: Corridor Relay E (Central Corridor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="27.50" y="12.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>4</id></interface_config>
      </mote>
      <!-- Node 5: Loading Bay Node (Central Corridor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="34.50" y="12.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>5</id></interface_config>
      </mote>
      <!-- Node 6: CNC Lathe 1 (CNC Hall) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="13.50" y="5.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>6</id></interface_config>
      </mote>
      <!-- Node 7: CNC Milling (CNC Hall) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="18.50" y="8.20" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>7</id></interface_config>
      </mote>
      <!-- Node 8: Hydraulic Press (CNC Hall (Shadowed)) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="24.00" y="4.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>8</id></interface_config>
      </mote>
      <!-- Node 9: Welding Robot 1 (Welding Bay) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="4.00" y="21.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>9</id></interface_config>
      </mote>
      <!-- Node 10: Assembly Entry (Welding Bay) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="9.80" y="16.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>10</id></interface_config>
      </mote>
      <!-- Node 11: Welding Cell 2 (Assembly Hall) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="17.00" y="22.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>11</id></interface_config>
      </mote>
      <!-- Node 12: QA Bench (Assembly Hall) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="22.00" y="16.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>12</id></interface_config>
      </mote>
      <!-- Node 13: Air Compressor (Boiler Room) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="29.50" y="7.20" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>13</id></interface_config>
      </mote>
      <!-- Node 14: Main Boiler (Boiler Room (Deep)) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="37.50" y="3.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>14</id></interface_config>
      </mote>
      <!-- Node 15: Pack Sealer (Cold Warehouse) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="34.50" y="17.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>15</id></interface_config>
      </mote>
      <!-- Node 16: Cold Corner (Cold Warehouse (Deep)) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="38.00" y="22.80" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>16</id></interface_config>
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
      <viewport>14.0 0.0 0.0 14.0 30.0 30.0</viewport>
    </plugin_config>
    <bounds x="1" y="1" height="460" width="660" z="3" />
  </plugin>
  <plugin>
    org.contikios.cooja.plugins.LogListener
    <plugin_config>
      <filter>FOG_INPUT</filter>
      <formatted_time />
      <coloring />
    </plugin_config>
    <bounds x="665" y="1" height="460" width="620" z="2" />
  </plugin>
  <plugin>
    org.contikios.cooja.plugins.ScriptRunner
    <plugin_config>
      <scriptfile>[CONFIG_DIR]/simulation_factory.js</scriptfile>
      <active>true</active>
    </plugin_config>
    <bounds x="1" y="465" height="260" width="1284" z="1" />
  </plugin>
</simconf>
