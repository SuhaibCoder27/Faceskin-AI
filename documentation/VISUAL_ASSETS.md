# Visual assets and attribution

Every file the redesigned site displays, where it came from, and the licence it was used under.
Nothing is loaded from an external server at run time: all assets are in `static/`.

## Photographs (`static/img/photos/`)

Source: Wikimedia Commons. Licences were read from each file's own metadata (API `extmetadata`) on 2026-12-22.
All are Creative Commons BY-SA, which allows reuse and adaptation with attribution and the same licence for the picture itself.
The pictures are shown with a "Photo credit" link to the About page, which repeats this table.

| File | Original | Author | Licence | Change made |
|---|---|---|---|---|
| `food-upma.webp` | [Idly upma 01.jpg](https://commons.wikimedia.org/wiki/File:Idly_upma_01.jpg) | Nandhinikandhasamy | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | cropped to 4:3, resized to 1200x900, WebP q80 |
| `food-fruit-stall.webp` | [Gudalur fruit stand, India.jpg](https://commons.wikimedia.org/wiki/File:Gudalur_fruit_stand,_India.jpg) | Prof. Mohamed Shareef from Mysore | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0) | cropped to 4:3, resized to 1200x900, WebP q80 |
| `food-greens.webp` | [Fresh Leafy Greens, Spinach, and Local Vegetables at a Traditional Indian Market.jpg](https://commons.wikimedia.org/wiki/File:Fresh_Leafy_Greens,_Spinach,_and_Local_Vegetables_at_a_Traditional_Indian_Market.jpg) | Compassfoodie | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | cropped to 4:3, resized to 1200x900, WebP q80 |
| `care-aloe-gel.webp` | [Aloe vera leaf showing the gel (1).JPG](https://commons.wikimedia.org/wiki/File:Aloe_vera_leaf_showing_the_gel_(1).JPG) | Ellywa | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | cropped to 4:3, resized to 1200x900, WebP q80 |
| `care-gram-flour.webp` | [Gram flour AvL.jpg](https://commons.wikimedia.org/wiki/File:Gram_flour_AvL.jpg) | AlexanderVanLoon | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0) | cropped to 4:3, resized to 1200x900, WebP q80 |

Rules followed: no watermarks, no brand packaging, no before-and-after images, no faces from stock sites.
Food and produce photographs are labelled as general pictures and are never shown as the user's own meals.

## Illustrations (`templates/partials/art/`, `static/img/sprite.svg`)

Original line drawings made for this project (hero face, skincare product shapes, stretching, calm sitting figure) and a small
icon set. They carry no third-party copyright and use `currentColor`, so they follow the light and dark themes.
They show generic shapes only: no brand names or fake packaging.

## Typefaces (`static/fonts/`)

| Font | Use | Licence |
|---|---|---|
| Playfair Display 500, 600 | Headings | SIL Open Font License 1.1 (via Fontsource) |
| Manrope 400, 500, 700 | Body text | SIL Open Font License 1.1 (via Fontsource) |

Tamil text falls back to the system Tamil font (Noto Sans Tamil or Nirmala UI).

## Still missing (needs your decision)

* **A hero photograph of a real face.** None was found with a licence and a clear model release that is safe to use for a
  skin-care product, so the home page uses the original line illustration. To use a photograph, add `static/img/photos/hero.webp`
  and a credit row here and on the About page.
* **Product-category photographs** (cleanser, moisturiser, sunscreen), **yoga/meditation photographs** and
  **morning/night routine photographs** were not found in a consistent, brand-free style, so original illustrations are used instead.
