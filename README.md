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

## Brief overview
U-till is a completely open source handheld device, aiming to put as many features and uses into a fully transparent pocketable device for the benefit of the people, not a big private company. The main display is a 300 “Neo-pixel” matrix with a 3:4 aspect ratio and a 120 degree (per pixel) viewing angle. For main device interaction, we have a D-pad, two select buttons, and a menu button (positioning is similar to the Nintendo Game boy). This device runs on an RP2354A, has an expanded storage option via micro SD card, connects to the onboard ESP32-C6FH4 for wireless communication, and includes a highway of I2C communication lines with different IC’s dedicated to independent functions. You can interface with firmware and charge U-till with its USB-C connector. U-tills stock firmware, implements a current limit for charging the LiPo battery, this will hopefully negate serious heat generation in turn extending overall battery longevity.
