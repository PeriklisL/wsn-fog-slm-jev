<?xml version="1.0" encoding="UTF-8"?>
<simconf version="2022112801">
  <simulation>
    <title>56000m2 Expanded Factory + Car Park EV Chargers &amp; Outdoor IoT (350x160m - 80 Nodes - +30% Obstacle Loss)</title>
    <randomseed>101</randomseed>
    <motedelay_us>1000000</motedelay_us>
    <radiomedium>
      org.contikios.mrm.MRM
      <frequency value="2400.0" />
      <tx_power value="3.0" />
      <rx_sensitivity value="-92.5" />
      <bg_noise_mean value="-100.0" />
      <bg_noise_var value="1.5" />
      <snr_threshold value="6.0" />
      <system_gain_mean value="-10.5" />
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
        <obst>0.00;0.00;350.00;0.40</obst>
        <obst>0.00;159.60;161.00;0.40</obst>
        <obst>186.00;159.60;164.00;0.40</obst>
        <obst>0.00;0.50;0.40;159.00</obst>
        <obst>349.60;0.50;0.40;159.00</obst>
        <obst>31.20;27.70;0.65;29.80</obst>
        <obst>31.20;63.20;0.65;39.40</obst>
        <obst>31.20;26.90;64.30;0.65</obst>
        <obst>102.80;26.90;78.10;0.65</obst>
        <obst>188.30;26.90;94.50;0.65</obst>
        <obst>31.20;103.40;28.90;0.65</obst>
        <obst>67.50;103.40;102.30;0.65</obst>
        <obst>179.40;103.40;64.10;0.65</obst>
        <obst>251.80;103.40;31.00;0.65</obst>
        <obst>282.20;27.70;0.75;30.50</obst>
        <obst>282.20;66.80;0.75;36.40</obst>
        <obst>283.10;46.00;42.90;0.65</obst>
        <obst>325.35;46.80;0.65;41.10</obst>
        <obst>283.10;88.70;4.40;0.65</obst>
        <obst>293.00;88.70;3.20;0.65</obst>
        <obst>301.80;88.70;3.20;0.65</obst>
        <obst>310.50;88.70;14.70;0.65</obst>
        <obst>32.00;52.00;32.60;0.60</obst>
        <obst>32.00;77.20;32.60;0.60</obst>
        <obst>64.80;52.80;0.60;7.20</obst>
        <obst>64.80;68.20;0.60;8.80</obst>
        <obst>108.70;27.70;0.60;28.70</obst>
        <obst>152.20;27.70;0.60;22.30</obst>
        <obst>194.20;27.70;1.00;28.40</obst>
        <obst>65.60;56.60;4.80;0.60</obst>
        <obst>77.80;56.60;30.70;0.60</obst>
        <obst>109.50;56.60;5.80;0.60</obst>
        <obst>122.70;56.60;36.80;0.60</obst>
        <obst>166.90;56.60;27.10;0.60</obst>
        <obst>195.40;56.30;48.10;1.00</obst>
        <obst>250.90;56.30;31.10;1.00</obst>
        <obst>132.90;72.40;0.60;30.80</obst>
        <obst>217.40;72.80;1.00;30.40</obst>
        <obst>65.60;71.60;4.80;0.60</obst>
        <obst>77.80;71.60;37.50;0.60</obst>
        <obst>122.70;71.60;10.00;0.60</obst>
        <obst>133.70;71.60;26.60;0.60</obst>
        <obst>167.60;71.60;36.10;0.60</obst>
        <obst>211.10;71.60;6.10;0.60</obst>
        <obst>218.60;71.50;25.60;1.00</obst>
        <obst>251.60;71.50;30.40;1.00</obst>
        <obst>217.40;57.50;0.80;2.00</obst>
        <obst>217.40;68.90;0.80;2.40</obst>
        <obst>79.50;40.20;12.70;12.30</obst>
        <obst>88.40;77.30;15.60;11.00</obst>
        <obst>223.90;32.30;14.10;6.30</obst>
        <obst>190.50;150.00;9.00;8.20</obst>
      </obstacles>
    </radiomedium>
    <events>
      <logoutput>180000</logoutput>
    </events>
    <motetype>
      org.contikios.cooja.contikimote.ContikiMoteType
      <description>Expanded Site 350x160m 80-Node Industrial &amp; EV/IoT CoAP Node</description>
      <source>[CONFIG_DIR]/sensor-node-site.c</source>
      <commands>$(MAKE) -j$(CPUS) sensor-node-site.cooja TARGET=cooja</commands>
      <firmware>[CONFIG_DIR]/build/cooja/sensor-node-site.cooja</firmware>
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
      <!-- Node 1: Gateway / DODAG Root (Indoor Fog) (Control &amp; Server Room | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="48.00" y="64.80" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>1</id></interface_config>
      </mote>
      <!-- Node 2: West Exterior Door Bridge (Control &amp; Server Room | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="34.00" y="60.40" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>2</id></interface_config>
      </mote>
      <!-- Node 3: Server Rack Thermal Sensor (Control &amp; Server Room | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="58.50" y="55.80" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>3</id></interface_config>
      </mote>
      <!-- Node 4: AGV Spine Relay 1 (W) (AGV Logistics Spine | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="74.00" y="64.20" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>4</id></interface_config>
      </mote>
      <!-- Node 5: AGV Fast-Charge Pad W (AGV Logistics Spine | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="102.00" y="64.20" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>5</id></interface_config>
      </mote>
      <!-- Node 6: AGV Spine Relay 2 (MW) (AGV Logistics Spine | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="119.00" y="64.20" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>6</id></interface_config>
      </mote>
      <!-- Node 7: AGV Spine Relay 3 (C) (AGV Logistics Spine | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="163.50" y="64.20" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>7</id></interface_config>
      </mote>
      <!-- Node 8: AGV Spine Relay 4 (ME) (AGV Logistics Spine | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="207.00" y="64.20" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>8</id></interface_config>
      </mote>
      <!-- Node 9: AGV Spine Relay 5 (E) (AGV Logistics Spine | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="247.50" y="64.20" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>9</id></interface_config>
      </mote>
      <!-- Node 10: East Wing Spine Bridge (AGV Logistics Spine | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="276.00" y="62.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>10</id></interface_config>
      </mote>
      <!-- Node 11: Stamping Door Relay (Stamping &amp; Presses | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="74.00" y="52.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>11</id></interface_config>
      </mote>
      <!-- Node 12: Fiber Laser Cutter A (Stamping &amp; Presses | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="45.00" y="36.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>12</id></interface_config>
      </mote>
      <!-- Node 13: Hydraulic Press A (Stamping &amp; Presses | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="68.00" y="34.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>13</id></interface_config>
      </mote>
      <!-- Node 14: North Stamping Door Bridge (Stamping &amp; Presses | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="99.10" y="29.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>14</id></interface_config>
      </mote>
      <!-- Node 15: Heavy Press B (Steel-Shadowed) (Stamping &amp; Presses | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="99.50" y="47.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>15</id></interface_config>
      </mote>
      <!-- Node 16: Welding Door Relay (Robotic Welding | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="119.00" y="52.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>16</id></interface_config>
      </mote>
      <!-- Node 17: Robotic Welder Cell 1 (Robotic Welding | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="118.00" y="35.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>17</id></interface_config>
      </mote>
      <!-- Node 18: Robotic Welder Cell 2 (Robotic Welding | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="138.00" y="35.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>18</id></interface_config>
      </mote>
      <!-- Node 19: Weld Fume Extractor (Robotic Welding | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="142.00" y="48.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>19</id></interface_config>
      </mote>
      <!-- Node 20: Paint Shop Door Relay (Paint &amp; Ovens | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="163.50" y="52.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>20</id></interface_config>
      </mote>
      <!-- Node 21: Electrostatic Coat Booth (Paint &amp; Ovens | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="162.00" y="36.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>21</id></interface_config>
      </mote>
      <!-- Node 22: North Oven Door Bridge (Paint &amp; Ovens | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="184.50" y="29.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>22</id></interface_config>
      </mote>
      <!-- Node 23: Curing Oven Thermal (Paint &amp; Ovens | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="184.00" y="46.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>23</id></interface_config>
      </mote>
      <!-- Node 24: Cold Airlock Relay (Metal Cold Storage | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="247.50" y="51.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>24</id></interface_config>
      </mote>
      <!-- Node 25: Chiller Compressor W (Metal Cold Storage | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="206.00" y="46.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>25</id></interface_config>
      </mote>
      <!-- Node 26: Cryo Rack West (Metal Cold Storage | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="212.00" y="34.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>26</id></interface_config>
      </mote>
      <!-- Node 27: Cold Rack East (Metal Cold Storage | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="256.00" y="34.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>27</id></interface_config>
      </mote>
      <!-- Node 28: Deep Cold Corner NE (Metal Cold Storage | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="275.00" y="33.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>28</id></interface_config>
      </mote>
      <!-- Node 29: CNC West Door Relay (5-Axis CNC Hall | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="74.00" y="76.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>29</id></interface_config>
      </mote>
      <!-- Node 30: CNC East Door Relay (5-Axis CNC Hall | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="119.00" y="76.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>30</id></interface_config>
      </mote>
      <!-- Node 31: CMM Metrology Lab (5-Axis CNC Hall | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="44.00" y="91.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>31</id></interface_config>
      </mote>
      <!-- Node 32: South CNC Door Bridge (5-Axis CNC Hall | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="63.80" y="100.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>32</id></interface_config>
      </mote>
      <!-- Node 33: 5-Axis CNC Spindle (Shadowed) (5-Axis CNC Hall | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="96.50" y="95.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>33</id></interface_config>
      </mote>
      <!-- Node 34: Assembly West Door Relay (Assembly &amp; Packaging | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="163.80" y="76.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>34</id></interface_config>
      </mote>
      <!-- Node 35: Assembly East Door Relay (Assembly &amp; Packaging | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="207.00" y="76.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>35</id></interface_config>
      </mote>
      <!-- Node 36: Conveyor Drive Motor (Assembly &amp; Packaging | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="148.00" y="92.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>36</id></interface_config>
      </mote>
      <!-- Node 37: South Assembly Door Bridge (Assembly &amp; Packaging | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="174.60" y="100.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>37</id></interface_config>
      </mote>
      <!-- Node 38: Boiler Fire-Door Relay (Boiler Plant (Firewall) | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="247.80" y="76.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>38</id></interface_config>
      </mote>
      <!-- Node 39: Steam Turbine Vibration (Boiler Plant (Firewall) | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="228.00" y="92.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>39</id></interface_config>
      </mote>
      <!-- Node 40: High-Pressure Boiler SE (Boiler Plant (Firewall) | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="272.00" y="95.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>40</id></interface_config>
      </mote>
      <!-- Node 41: Automated Wing Palletizer (New Logistics Wing | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="299.00" y="62.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>41</id></interface_config>
      </mote>
      <!-- Node 42: Loading Wing Dock Bridge (New Logistics Wing | indoor) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="299.00" y="85.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>42</id></interface_config>
      </mote>
      <!-- Node 43: Outdoor Car-Park Gateway Relay (Car Park (Open Field) | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="63.80" y="110.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>43</id></interface_config>
      </mote>
      <!-- Node 44: EV Fast Charger 1 (150kW DC) (Car Park EV Chargers | outdoor_ev) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="120.50" y="128.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>44</id></interface_config>
      </mote>
      <!-- Node 45: EV Fast Charger 2 (150kW DC) (Car Park EV Chargers | outdoor_ev) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="120.50" y="136.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>45</id></interface_config>
      </mote>
      <!-- Node 46: EV Accessible Charger 3 (Car Park EV Chargers | outdoor_ev) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="129.50" y="128.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>46</id></interface_config>
      </mote>
      <!-- Node 47: EV Accessible Charger 4 (Car Park EV Chargers | outdoor_ev) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="129.50" y="136.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>47</id></interface_config>
      </mote>
      <!-- Node 48: EV AC Charger 5 (22kW) (Car Park EV Chargers | outdoor_ev) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="108.00" y="128.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>48</id></interface_config>
      </mote>
      <!-- Node 49: EV AC Charger 6 (22kW) (Car Park EV Chargers | outdoor_ev) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="108.00" y="136.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>49</id></interface_config>
      </mote>
      <!-- Node 50: EV AC Charger 7 (22kW) (Car Park EV Chargers | outdoor_ev) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="96.00" y="128.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>50</id></interface_config>
      </mote>
      <!-- Node 51: EV Fleet V2G Charger 8 (Car Park EV Chargers | outdoor_ev) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="96.00" y="136.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>51</id></interface_config>
      </mote>
      <!-- Node 52: EV Smart Transformer &amp; Meter (Car Park EV Chargers | outdoor_ev) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="114.00" y="121.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>52</id></interface_config>
      </mote>
      <!-- Node 53: Parking Bay A1 Occupancy IoT (Car Park (Open Field) | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="46.00" y="128.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>53</id></interface_config>
      </mote>
      <!-- Node 54: Parking Bay A2 Occupancy IoT (Car Park (Open Field) | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="62.00" y="128.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>54</id></interface_config>
      </mote>
      <!-- Node 55: Parking Bay A3 Occupancy IoT (Car Park (Open Field) | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="78.00" y="128.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>55</id></interface_config>
      </mote>
      <!-- Node 56: Parking West Access Sensor (Car Park (Open Field) | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="35.00" y="141.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>56</id></interface_config>
      </mote>
      <!-- Node 57: Parking South B1 Occupancy IoT (Car Park (Open Field) | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="54.00" y="149.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>57</id></interface_config>
      </mote>
      <!-- Node 58: Parking South B2 Occupancy IoT (Car Park (Open Field) | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="78.00" y="149.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>58</id></interface_config>
      </mote>
      <!-- Node 59: Solar Carport Inverter IoT (Car Park (Open Field) | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="104.00" y="149.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>59</id></interface_config>
      </mote>
      <!-- Node 60: Car Park Air-Quality &amp; PM2.5 IoT (Car Park (Open Field) | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="136.00" y="149.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>60</id></interface_config>
      </mote>
      <!-- Node 61: Central Courtyard Relay (Main Gate (Open Field) | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="174.60" y="110.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>61</id></interface_config>
      </mote>
      <!-- Node 62: Inbound ANPR Camera &amp; Radar (Main Gate &amp; Security | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="163.00" y="132.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>62</id></interface_config>
      </mote>
      <!-- Node 63: Outbound RFID Barrier IoT (Main Gate &amp; Security | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="184.00" y="132.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>63</id></interface_config>
      </mote>
      <!-- Node 64: Main Gate Truck Weighbridge (Main Gate &amp; Security | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="173.50" y="153.50" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>64</id></interface_config>
      </mote>
      <!-- Node 65: Security Guardhouse IoT Hub (Main Gate &amp; Security | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="188.50" y="151.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>65</id></interface_config>
      </mote>
      <!-- Node 66: South Loading Yard Relay (Loading Yard (Open) | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="247.80" y="110.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>66</id></interface_config>
      </mote>
      <!-- Node 67: Dock Bay 1 Reefer Truck IoT (Truck Loading Yard | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="290.20" y="99.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>67</id></interface_config>
      </mote>
      <!-- Node 68: Dock Bay 2 Freight Leveler IoT (Truck Loading Yard | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="299.00" y="99.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>68</id></interface_config>
      </mote>
      <!-- Node 69: Dock Bay 3 Trailer Temp IoT (Truck Loading Yard | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="307.80" y="99.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>69</id></interface_config>
      </mote>
      <!-- Node 70: Yard Apron Acoustic &amp; Dust IoT (Truck Loading Yard | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="238.00" y="130.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>70</id></interface_config>
      </mote>
      <!-- Node 71: e-Truck Megawatt Charger (Truck Loading Yard | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="272.00" y="128.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>71</id></interface_config>
      </mote>
      <!-- Node 72: Yard Smart Floodlight Mast (Truck Loading Yard | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="268.00" y="148.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>72</id></interface_config>
      </mote>
      <!-- Node 73: Parked Reefer Cold-Chain IoT (Truck Loading Yard | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="290.00" y="145.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>73</id></interface_config>
      </mote>
      <!-- Node 74: BESS Grid Battery Container (Truck Loading Yard | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="322.00" y="147.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>74</id></interface_config>
      </mote>
      <!-- Node 75: West Perimeter Smart Pole (Perimeter Open Field | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="14.00" y="60.40" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>75</id></interface_config>
      </mote>
      <!-- Node 76: SW Perimeter Streetlight IoT (Perimeter Open Field | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="14.00" y="124.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>76</id></interface_config>
      </mote>
      <!-- Node 77: NW Perimeter Weather Mast (Perimeter Open Field | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="78.00" y="12.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>77</id></interface_config>
      </mote>
      <!-- Node 78: North Perimeter Solar Mast (Perimeter Open Field | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="184.50" y="12.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>78</id></interface_config>
      </mote>
      <!-- Node 79: NE Perimeter Air &amp; Wind IoT (Perimeter Open Field | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="255.00" y="12.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>79</id></interface_config>
      </mote>
      <!-- Node 80: East Perimeter Logistics Mast (Perimeter Open Field | outdoor_iot) -->
      <mote>
        <interface_config>org.contikios.cooja.interfaces.Position<pos x="338.00" y="98.00" /></interface_config>
        <interface_config>org.contikios.cooja.contikimote.interfaces.ContikiMoteID<id>80</id></interface_config>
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
      <viewport>2.35 0.0 0.0 2.35 24.0 16.0</viewport>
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
    org.contikios.cooja.plugins.ScriptRunner
    <plugin_config>
      <scriptfile>[CONFIG_DIR]/simulation_factory_site.js</scriptfile>
      <active>true</active>
    </plugin_config>
    <bounds x="1" y="850" height="200" width="1360" z="0" />
  </plugin>
</simconf>
