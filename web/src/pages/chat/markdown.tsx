import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

/** Whether a link leads into this console (e.g. an agent's sign-in link): it then
 * opens in the same tab, like any other page of the console. */
function ownPage(href: string | undefined): boolean {
  if (!href) return false;
  try {
    return new URL(href, window.location.href).origin === window.location.origin;
  } catch {
    return false;
  }
}

/** Agent replies are Markdown. Raw HTML in them is not rendered (react-markdown's default).
 * Links elsewhere open in a new tab. */
export function Markdown({ text }: { text: string }) {
  return (
    <div className="prose-chat text-[15px] md:text-sm">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          a: ({ node: _node, ...props }) =>
            ownPage(props.href) ? <a {...props} /> : <a {...props} target="_blank" rel="noopener noreferrer" />,
        }}
      >
        {text}
      </ReactMarkdown>
    </div>
  );
}
