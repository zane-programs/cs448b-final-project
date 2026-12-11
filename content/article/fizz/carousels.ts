import p2mW5 from "./data/2mW5xJ0dyrMW0Ve7SK54.json";
import p4CHn from "./data/4CHnHXCeUvy09Wsu5lC2.json";
import p6c74 from "./data/6c74432b-ae6d-472b-a133-6bc34206b00e.json";
import p7MWH from "./data/7MWHIH8E1eIfamO8MwQf.json";
import p05cf from "./data/05cf38f3-141a-4e6f-8b24-416d7718ce5e.json";
import p34b7 from "./data/34b7a0f6-9f29-497f-aa10-a29235c4004d.json";
import p38rI from "./data/38rIZXE8d2ltlri9tvUn.json";
import p42aZ from "./data/42aZ9xQNhBha3OJSSkY3.json";
import p58b0 from "./data/58b04acc-4420-42e0-bdc3-1d0883ff1c4c.json";
import p71eb from "./data/71eb5974-874d-48a7-8de8-e201425eeec8.json";
import p984c from "./data/984ccd7f-73c7-4ae5-9786-701ed6e18c3b.json";
import p2258 from "./data/2258a31c-5153-450a-81a6-37cfbe86ca38.json";
import p8156 from "./data/81568ea0-491c-42f5-8ca4-9448e1cfab62.json";
import p888 from "./data/888190bb-8747-4ab1-8f23-62dd9e7bd53a.json";
import pAfyP from "./data/AfyP5KF67C1WVZbFCJUM.json";
import pc7d3 from "./data/c7d3c129-880d-460d-a28f-7b5bdf552f99.json";
import pc990 from "./data/c9901346-f736-423b-88e6-d06b2b0134d9.json";
import pcU07 from "./data/cU07bOfjpJW4iPib71oP.json";
import pd361 from "./data/d3615c19-f4ce-4275-8268-188ac2bd0dbc.json";
import ped97 from "./data/ed97b8d2-5ff5-4fd4-a046-6cae53a3eb78.json";
import pff2e from "./data/ff2e3305-b0d7-4eee-8f6a-01d22c69a25a.json";
import pG0xe from "./data/G0xeJoB6l07Ek31F7JPx.json";
import pgiMk from "./data/giMkzi6IGclZE6VUPUSm.json";
import pMf59 from "./data/Mf59yvOeRjse7PTWTcU8.json";
import pMZdI from "./data/MZdIrefFAM5r2Hx9a8TY.json";
import type { FizzImage, FizzResponse } from "./FizzPost";
import hamSalad from "./media/b707e361-fb2d-4efa-b9d8-5ec65fd59e28.jpg";
import salmonSign from "./media/nCrblI7OO9E3ECdDIN1C.jpg";
import hashBrownMenu from "./media/qBKTnGa5XNHnsRqk5GLn.jpg";
import redRiceSign from "./media/u9cqyYeYdjYrS74l9xxF.jpg";

export interface Slide {
  post: FizzResponse;
  image?: FizzImage;
}

export const fish: Slide[] = [
  { post: p4CHn },
  { post: p05cf },
  { post: p984c },
  { post: p71eb },
  { post: pMf59 },
  { post: pcU07 },
];

export const labels: Slide[] = [
  {
    post: p6c74,
    image: {
      ...redRiceSign,
      alt: "A dining hall sign for Chamorro Red Rice, with “fd&c red color #40” highlighted in its ingredient list.",
    },
  },
  {
    post: pff2e,
    image: {
      ...salmonSign,
      alt: "A dining hall sign for Salmon Cream Cheese with the V for vegetarian box ticked and fish ticked as an allergen.",
    },
  },
  {
    post: pc990,
    image: {
      ...hamSalad,
      alt: "A close-up of a salad with diced ham and chickpeas, with an inset photo of the dish's sign at the counter.",
    },
  },
  { post: p2mW5 },
  {
    post: pMZdI,
    image: {
      ...hashBrownMenu,
      alt: "Arrillaga's breakfast menu for June 17, 2024, listing the hash brown patty's ingredients, with six oils among them.",
    },
  },
  { post: p42aZ },
  { post: p58b0 },
];

// complaints and praise take turns
export const verdicts: Slide[] = [
  { post: pc7d3 },
  { post: p888 },
  { post: pAfyP },
  { post: p34b7 },
  { post: pG0xe },
  { post: p8156 },
];

export const polls: Slide[] = [
  { post: p38rI },
  { post: p7MWH },
  { post: pgiMk },
  { post: pd361 },
  { post: ped97 },
  { post: p2258 },
];
