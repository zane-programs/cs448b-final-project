# Fizz posts

The posts in these carousels belong to their anonymous authors on Fizz. Each card links to the
post on web.fizz.social, so a reader with the app can see it in context.

`data/<postID>.json` (named `data/` so Biome leaves the captured bytes alone) is the response the public post page (`https://web.fizz.social/post/<postID>`)
received from `POST https://api510.pineapple-connect.com/api/v1/public/posts/by-id` when it was
opened in an ordinary browser, without signing in, on 2026-12-10. It was copied from the page's own
network traffic; vote, comment and share counts are as of that day. One thing was removed: each
response also carried the post's top comments (`result.comments`, with their text, dates, scores and
replies) and, for some posts, `result.nextCursor` (the ID of the next comment to load). The card never
shows comments, some comments name dining staff, and these files ship in the page, so both fields
were deleted. The comment count the card shows (`result.post.commentCount`) is kept. Everything
else, the whole `result.post` object, is exactly as the page received it.

`media/` holds copies of the media those pages loaded, so the article never loads from Fizz.

`FizzPost.tsx` draws one post. Its sizes, colours and icons were measured from web.fizz.social.
Votes and counts are shown but cannot be used; the whole card opens the post in a new tab.
The carousel that holds these cards is `content/article/Carousel.tsx`; it takes any children as slides and knows nothing about Fizz.
`carousels.ts` says which posts go in which carousel.
