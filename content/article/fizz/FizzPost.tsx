import type { CSSProperties, ReactNode } from "react";

export interface FizzResponse {
  result: {
    post: {
      postID: string;
      postType?: string;
      text: string;
      flair: string;
      date: number;
      visibility: string;
      likesMinusDislikes: number;
      commentCount: number;
      refizzCount: number;
      numShares: number;
      media: unknown[];
      pollOptions?: { id: number; text: string; numVotes: number }[];
      primaryIdentity: { type: string; name: string; color?: { r: number; g: number; b: number } };
    };
  };
}

const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
const day = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  year: "numeric",
  timeZone: "America/Los_Angeles",
});

export interface FizzImage {
  src: string;
  width: number;
  height: number;
  alt: string;
}

export default function FizzPost({
  post: response,
  image,
}: {
  post: FizzResponse;
  image?: FizzImage;
}) {
  const post = response.result.post;
  const color = post.primaryIdentity.color;
  const when = new Date(post.date * 1000);
  const url = `https://web.fizz.social/post/${post.postID}`;
  return (
    <article
      className="fizz-card"
      style={
        color
          ? ({ "--fizz-identity": `rgb(${color.r} ${color.g} ${color.b})` } as CSSProperties)
          : undefined
      }
    >
      <div className="fizz-top">
        <div className="fizz-main">
          <div className="fizz-byline">
            <Avatar />
            <div>
              <div className="fizz-name">
                <span>{post.primaryIdentity.name}</span>
                <time dateTime={when.toISOString()}>{day.format(when)}</time>
              </div>
            </div>
          </div>
          {post.flair && (
            <span className={`fizz-flair fizz-flair-${post.flair.toLowerCase()}`}>
              {flairIcons[post.flair]}
              {post.flair}
            </span>
          )}
          <p className="fizz-text">{post.text}</p>
        </div>
        <div className="fizz-score">
          <svg width="22" height="12" viewBox="0 0 22 12" aria-hidden="true">
            <polyline points="1.4,10.6 11,1.4 20.6,10.6" />
          </svg>
          <span>
            {compact.format(post.likesMinusDislikes)}
            <span className="sr-only"> points</span>
          </span>
          <svg width="22" height="12" viewBox="0 0 22 12" aria-hidden="true">
            <polyline points="1.4,1.4 11,10.6 20.6,1.4" />
          </svg>
        </div>
      </div>
      {image && (
        <img
          className="fizz-image"
          src={image.src}
          width={image.width}
          height={image.height}
          alt={image.alt}
        />
      )}
      {post.pollOptions && <Poll options={post.pollOptions} />}
      <div className="fizz-actions">
        <span className="fizz-action" aria-hidden="true">
          <Send />
        </span>
        <span className="fizz-action">
          <Bubble />
          {post.commentCount > 0 && compact.format(post.commentCount)}
          <span className="sr-only"> comments</span>
        </span>
        <span className="fizz-action">
          <Refizz />
          {post.refizzCount > 0 && compact.format(post.refizzCount)}
          {post.refizzCount > 0 && <span className="sr-only"> refizzes</span>}
        </span>
        <span className="fizz-action">
          <Share />
          {post.numShares > 0 && compact.format(post.numShares)}
          {post.numShares > 0 && <span className="sr-only"> shares</span>}
        </span>
        <a className="fizz-open" href={url} target="_blank" rel="noopener noreferrer">
          <FizzMark />
          Open in Fizz<span className="sr-only"> (opens in a new tab)</span>
        </a>
      </div>
    </article>
  );
}

function Poll({ options }: { options: { id: number; text: string; numVotes: number }[] }) {
  const total = options.reduce((sum, o) => sum + o.numVotes, 0);
  const top = Math.max(...options.map((o) => o.numVotes));
  return (
    <div className="fizz-poll">
      <ul>
        {options.map((o) => {
          const share = total ? Math.round((o.numVotes / total) * 100) : 0;
          return (
            <li key={o.id} className={o.numVotes === top ? "fizz-leader" : undefined}>
              <span className="fizz-bar" style={{ width: `${share}%` }} />
              <span className="fizz-option">{o.text}</span>
              <span className="fizz-percent">{share}%</span>
            </li>
          );
        })}
      </ul>
      <p className="fizz-total">{compact.format(total)} votes</p>
    </div>
  );
}

function Avatar() {
  return (
    <span className="fizz-avatar" aria-hidden="true">
      <svg viewBox="0 0 44 44" aria-hidden="true">
        <path
          fill="#fff"
          d="M30.0809 29.8511C30.7312 26.9061 29.0729 23.9888 27.6145 21.9127C26.1559 19.8365 23.266 17.3188 20.6685 15.9814C14.9311 13.1929 12.4248 15.0804 12.4248 15.0804C10.5264 16.2369 11.517 19.0107 14.4937 19.5766C17.853 20.215 21.0578 18.4421 21.9204 18.0356C23.0347 18.5882 25.3896 20.8482 25.6777 21.3129C25.5229 21.6339 23.7754 26.8897 25.5961 29.792C27.4166 32.6945 29.6434 31.5488 30.0809 29.8511ZM22.4147 24.841C22.4578 24.2987 22.5278 23.7245 22.6294 23.1158L20.4848 21.2388C20.3561 21.2857 19.7326 21.5054 18.8333 21.7066L22.4147 24.841ZM22.4844 27.9362C22.4384 27.6149 22.4042 27.2767 22.3839 26.92L16.7884 22.0226C16.4679 22.0491 16.1374 22.0647 15.8012 22.0653C15.7564 22.3493 15.7126 22.6712 15.6773 23.019L21.5917 28.1955C21.9306 28.1097 22.2321 28.0193 22.4844 27.9362ZM19.5696 28.5317L15.6121 25.0679C15.664 26.1585 15.8781 27.2736 16.4056 28.1594C17.4471 28.537 18.554 28.6069 19.5696 28.5317ZM26.7664 33.7465C26.7664 33.7465 24.3763 33.1859 23.1174 30.2586C23.1094 30.2648 23.1022 30.2714 23.0939 30.2774C20.2715 31.2833 17.4239 30.9 16.9241 30.8026C16.4242 30.7052 14.8841 30.1918 14.6628 30.1201C14.5924 29.9116 13.8574 28.4751 13.7076 27.9567C12.7297 24.9873 13.3965 21.7748 13.3965 21.7748L13.3963 21.774C12.6558 21.5748 11.9396 21.2597 11.2961 20.7858C7.77553 18.1927 8.79881 14.4617 11.0603 13.0262C11.0603 13.0262 14.6929 10.4829 21.1072 13.5163C27.5215 16.5496 30.3139 21.5729 30.3139 21.5729C30.3139 21.5729 33.4904 26.2692 32.4372 30.5096C31.6843 33.3412 28.9441 34.5749 26.7664 33.7465ZM24.7996 12.559C24.9176 12.5596 25.0347 12.5645 25.1509 12.5718L25.608 10.7464C25.7397 10.2204 26.2777 9.89767 26.8035 10.0295C27.3294 10.1611 27.6519 10.6995 27.5203 11.2255L27.0717 13.017C28.2542 13.5075 29.2461 14.3635 29.9066 15.4443L31.5906 14.6409C32.0799 14.4074 32.6712 14.617 32.9044 15.1064L32.9045 15.1065C33.1379 15.596 32.9285 16.1875 32.4391 16.421L30.6446 17.2771C30.7397 17.7071 30.7903 18.1537 30.788 18.6126C30.7853 19.1289 30.7175 19.6296 30.5929 20.1073C29.6717 18.7283 28.5087 17.3828 27.1276 16.1509C25.6506 14.8334 24.0731 13.7784 22.4956 13.004C23.2063 12.7138 23.9842 12.5548 24.7996 12.559Z"
        />
      </svg>
    </span>
  );
}

// lucide icons, as web.fizz.social draws each flair
function FlairIcon({ children }: { children: ReactNode }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="12"
      height="12"
      fill="none"
      stroke="currentColor"
      strokeWidth="3"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

const flairIcons: Record<string, ReactNode> = {
  Poll: (
    <FlairIcon>
      <path d="M13 5h8M13 12h8M13 19h8m-18-2 2 2 4-4M3 7l2 2 4-4" />
    </FlairIcon>
  ),
  Question: (
    <FlairIcon>
      <circle cx="12" cy="12" r="10" />
      <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3M12 17h.01" />
    </FlairIcon>
  ),
  Confession: (
    <FlairIcon>
      <rect width="18" height="11" x="3" y="11" rx="2" ry="2" />
      <path d="M7 11V7a5 5 0 0 1 9.9-1" />
    </FlairIcon>
  ),
  PSA: (
    <FlairIcon>
      <path d="M11 6a13 13 0 0 0 8.4-2.8A1 1 0 0 1 21 4v12a1 1 0 0 1-1.6.8A13 13 0 0 0 11 14H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2zM6 14a12 12 0 0 0 2.4 7.2 2 2 0 0 0 3.2-2.4A8 8 0 0 1 10 14M8 6v8" />
    </FlairIcon>
  ),
};

// the mark from web.fizz.social/brand/logo_mark_white.svg
function FizzMark() {
  return (
    <svg viewBox="0 0 480 480" width="14" height="14" fill="currentColor" aria-hidden="true">
      <path d="M403.545 399.666C420.229 341.798 390.828 281.717 364.404 238.436C337.97 195.299 283.617 141.428 233.518 111.517C122.82 48.713 70.3556 83.2141 70.3556 83.2141C31.0534 103.821 47.2478 160.316 105.808 175.312C172.045 192.242 238.165 161.066 255.798 154.1C277.258 166.444 321.294 214.458 326.454 224.175C323.03 230.312 281.549 332.821 314.123 392.96C346.851 452.964 392.762 432.922 403.545 399.666ZM257.245 290.253C258.795 279.519 260.966 268.102 263.749 256.147L223.401 216.023C220.756 216.721 208.099 220.392 189.86 223.275L257.245 290.253ZM254.622 351.905C254.161 345.52 253.872 338.713 253.898 331.493L148.607 226.858C142.24 227.031 135.604 226.897 128.842 226.466C127.622 232.021 126.347 238.44 125.188 245.299L236.452 355.948C243.324 354.652 249.485 353.167 254.622 351.905ZM195.892 360.008L121.437 286.08C121.062 307.867 123.968 330.295 133.344 348.658C153.585 357.458 175.506 360.299 195.892 360.008ZM332.575 472.998C332.575 472.998 285.669 458.744 264.343 398.889C264.19 399.023 264.037 399.158 263.884 399.293C206.359 415.706 150.16 404.471 140.352 401.969C130.544 399.466 100.559 387.157 96.1819 385.578C95.0087 381.315 82.156 351.753 79.9286 341.356C64.269 280.995 81.5789 217.823 81.5789 217.823C67.0167 212.851 53.1674 205.758 40.9674 195.448C-26.0886 139.18 -0.935267 66.2518 45.9174 40.4929C45.9174 40.4929 121.506 -5.53482 245.416 63.0211C369.326 131.577 418.641 235.102 418.641 235.102C418.641 235.102 475.992 332.639 449.613 415.744C431.062 471.182 374.971 492.309 332.575 472.998ZM320.285 48.724C322.587 48.8706 325.024 49.1702 327.316 49.4606L338.696 13.6427C341.954 3.3063 353.147 -2.33609 363.485 0.922214C373.822 4.18052 379.466 15.3728 376.208 25.7093L365.018 60.8171C387.99 72.102 406.619 90.3322 418.482 112.753L453.02 98.9206C463.096 94.9404 474.627 99.8635 478.618 109.795C482.599 119.87 477.676 131.401 467.744 135.39L430.975 150.236C432.296 158.987 432.745 167.826 432.159 177.033C431.509 187.246 429.429 197.225 426.379 206.563C409.713 177.914 388.253 149.682 362.339 123.332C334.513 95.2724 304.486 72.272 274.111 54.7382C288.298 49.7198 304.037 47.5447 320.285 48.724Z" />
    </svg>
  );
}

function Send() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z" />
    </svg>
  );
}

function Bubble() {
  return (
    <svg viewBox="0 0 23.0762 20.459" fill="currentColor" aria-hidden="true">
      <path d="M11.3574 19.0137C17.9199 19.0137 22.7148 15.0098 22.7148 9.50195C22.7148 3.97461 17.9102 0 11.3574 0C4.79492 0 0 3.97461 0 9.50195C0 11.3281 0.537109 13.0273 1.47461 14.4043C1.93359 15.0879 2.09961 15.5664 2.09961 15.9668C2.09961 16.4844 1.94336 16.9043 1.49414 17.2949C0.722656 17.9492 1.12305 19.0137 2.13867 19.0137C3.35938 19.0137 4.7168 18.5938 5.72266 17.9004C7.37305 18.623 9.29688 19.0137 11.3574 19.0137ZM11.3574 17.4414C9.49219 17.4414 7.82227 17.0898 6.40625 16.4551C5.78125 16.1816 5.33203 16.2598 4.73633 16.6113C4.31641 16.875 3.82812 17.0996 3.33008 17.207C3.53516 16.8652 3.67188 16.4746 3.67188 15.9668C3.67188 15.2441 3.4082 14.4531 2.7832 13.5156C2.00195 12.3828 1.57227 11.0059 1.57227 9.50195C1.57227 4.92188 5.61523 1.57227 11.3574 1.57227C17.0996 1.57227 21.1426 4.92188 21.1426 9.50195C21.1426 14.082 17.0996 17.4414 11.3574 17.4414Z" />
    </svg>
  );
}

function Refizz() {
  return (
    <svg viewBox="0 0 21.2012 17.3926" fill="currentColor" aria-hidden="true">
      <path d="M8.65234 16.7773L8.65234 10.5957C8.65234 10.1953 8.42773 9.98047 8.02734 9.98047C7.8418 9.98047 7.66602 10.0391 7.51953 10.1562L3.82812 13.2129C3.52539 13.4766 3.50586 13.877 3.82812 14.1406L7.51953 17.207C7.66602 17.3242 7.8418 17.3926 8.02734 17.3926C8.42773 17.3926 8.65234 17.168 8.65234 16.7773ZM20.0195 8.35938C19.5508 8.35938 19.1992 8.7207 19.1992 9.18945L19.1992 10.1172C19.1992 11.7871 18.0371 12.8809 16.2695 12.8809L7.2168 12.8809C6.76758 12.8809 6.39648 13.252 6.39648 13.6914C6.39648 14.1406 6.76758 14.5117 7.2168 14.5117L16.1133 14.5117C19.0234 14.5117 20.8398 12.8613 20.8398 10.2344L20.8398 9.18945C20.8398 8.7207 20.4883 8.35938 20.0195 8.35938Z" />
      <path d="M12.1875 0.634766L12.1875 6.81641C12.1875 7.20703 12.4121 7.43164 12.8125 7.43164C12.998 7.43164 13.1738 7.36328 13.3203 7.24609L17.0117 4.18945C17.3242 3.93555 17.3438 3.53516 17.0117 3.26172L13.3203 0.195312C13.1738 0.078125 12.998 0.0195312 12.8125 0.0195312C12.4121 0.0195312 12.1875 0.234375 12.1875 0.634766ZM0.820312 9.05273C1.28906 9.05273 1.65039 8.69141 1.65039 8.22266L1.65039 7.29492C1.65039 5.625 2.80273 4.52148 4.57031 4.52148L13.6328 4.52148C14.0723 4.52148 14.4434 4.16016 14.4434 3.71094C14.4434 3.27148 14.0723 2.90039 13.6328 2.90039L4.72656 2.90039C1.82617 2.90039 0 4.54102 0 7.17773L0 8.22266C0 8.69141 0.361328 9.05273 0.820312 9.05273Z" />
    </svg>
  );
}

function Share() {
  return (
    <svg viewBox="0 0 21.582 17.9199" fill="currentColor" aria-hidden="true">
      <path d="M12.041 17.9102C12.5195 17.9102 12.9102 17.7148 13.3789 17.2754L21.084 10C21.4551 9.64844 21.582 9.27734 21.582 8.95508C21.582 8.62305 21.4648 8.26172 21.084 7.90039L13.3789 0.693359C12.8613 0.205078 12.5391 0 12.0605 0C11.377 0 10.8887 0.537109 10.8887 1.19141L10.8887 4.88281L10.6055 4.88281C3.58398 4.88281 0.527344 9.38477 0.527344 16.6016C0.527344 17.4414 1.00586 17.9102 1.5332 17.9102C1.94336 17.9102 2.39258 17.8125 2.73438 17.1875C4.43359 13.9941 6.82617 13.0371 10.6055 13.0371L10.8887 13.0371L10.8887 16.7676C10.8887 17.4219 11.377 17.9102 12.041 17.9102ZM12.5977 15.8105C12.5195 15.8105 12.4609 15.752 12.4609 15.6641L12.4609 11.8848C12.4609 11.6602 12.3633 11.5625 12.1387 11.5625L10.8301 11.5625C6.19141 11.5625 3.23242 13.1738 2.08008 15.625C2.05078 15.6934 2.03125 15.7227 1.98242 15.7227C1.94336 15.7227 1.91406 15.6934 1.91406 15.6152C2.10938 11.0059 4.12109 6.35742 10.8301 6.35742L12.1387 6.35742C12.3633 6.35742 12.4609 6.25977 12.4609 6.03516L12.4609 2.1582C12.4609 2.08008 12.5195 2.02148 12.6074 2.02148C12.666 2.02148 12.7246 2.06055 12.7734 2.09961L19.7266 8.76953C19.7949 8.83789 19.8242 8.89648 19.8242 8.95508C19.8242 9.01367 19.8047 9.0625 19.7266 9.14062L12.7637 15.7227C12.7148 15.7812 12.6562 15.8105 12.5977 15.8105Z" />
    </svg>
  );
}
