<p align="center">
  <a href="https://github.com/bearjhartjen/U-till">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="Images/u-till-header-dark.svg">
      <img alt="U-till" src="Images/u-till-header-light.svg" width="534">
    </picture>
  </a>
</p>

<h1 align="center">
  <img
    src="Images/u-till-render-iso.png"
    alt="U-till"
    width="500"
  >
  <br>
</h1>

<p align="center">
  <a href="https://htmlpreview.github.io/?https://raw.githubusercontent.com/bearjhartjen/U-till/master/HARDWARE/Kicadfiles/u-till/BOM/u-till.html">
    <strong>View Interactive BOM</strong>
  </a>
</p>

---

Using the XL-1010RGBC-WS2812B in a 300 pixel matrix, there will be four sections of 75 pixels, each of those four having their own dedicated control line. We will use the GPio of the RP2354A to control these. We’ll put mosfets on the matrix so the software can define power state and minimize quiescent power draw. A co-processor dedicated to wireless communications, the ESP32-C6FH4, then we would use host assisted flashing from the RP2354A, that way we only code the RP2354A in a drag and dropped .uf2 file, then the RP2354A will flash the required firmware to the wireless chip to set it all up. I found a really nice battery option made by Pkcell called the LP803860. We will then need all sorts of power conversion stuff. The whole U-till should have a physical on off switch to turn of everything, this would include charging, everything will be able to be able to get powered off via software making quiescent power draw not a major issue. I’m looking at very slow charging options to keep a good battery longevity, this would require a very capable charging IC. The whole unit should have power management control anyways though, for example, when plugged in, it should dedicate a set power to charging the battery and a set power to the unit itself. All power usage should be metered, which would provide more features down the road. As for form factor, the goal is still a AirPod pro 3 case size. I’m thinking a four layer PCB, one side would have mainly control and such, while the other would have the full RGB matrix, with some buttons (probably just a D-pad type deal) under it. The power switch would be on one of the sides. 
