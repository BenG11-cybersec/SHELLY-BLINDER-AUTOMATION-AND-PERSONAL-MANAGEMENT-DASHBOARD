/* ROOMS AND BLINDS CONFIGURATION
   Edit this file to add a new room, blind, or image. No code changes are needed.

   Room
     id       unique identifier, without accents
     name     display name
     image    room image (png/jpg), relative to the frontend folder. If the file does not exist yet, a placeholder drawing is shown.
     enabled  false = gray card labeled "Coming soon", cannot be opened
     blinds   the room's blinds

   Blind
     id       the SHELLY ID. Sent to the backend in the URL so it knows which device to communicate with.
     name     display name
     box      clickable area on the image IN PERCENT: x, y = top-left corner, w, h = width and height.
              Easiest way to measure: open the page at: http://<host_ip>:<port>/?edit#blinds
              Draw a rectangle over the window, copy the ready-to-use line shown at the bottom of the image, and paste it here.
   Testing without a backend: http://<host_ip>:<port>/?demo#blinds (the buttons move a simulated blind). */

const ROOMS = [
  { id: 'ID1', name: 'Room1', image: 'img/rooms/picture.png', enabled: true, blinds: [
    { id: 'shellyplus2pm-xxxxxxxxxxxxx', name: 'Blinder1',  box: { x: 23, y: 33, w:9, h: 44 } },
    { id: 'shellyplus2pm-xxxxxxxxxxxxx', name: 'Blinder2', box: { x: 56, y: 34, w: 14, h: 31 } }
  ] },
  { id: 'ID2',    name: 'Room2',    image: 'img/rooms/picture-name.png',    enabled: false, blinds: [] },
  { id: 'ID3', name: 'Room3', image: 'img/rooms/picture-name.png', enabled: false, blinds: [] },
  { id: 'ID4',  name: 'Room4',  image: 'img/rooms/picture-name.png',  enabled: false, blinds: [] }
];
