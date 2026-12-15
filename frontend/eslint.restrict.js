// Physical CSS is banned in inline `style` and Mantine `styles` objects, and Mantine's ml/mr/pl/pr props.
// Use logical ones: ms/me/ps/pe, marginInlineStart, insetInlineStart, textAlign 'start' | 'end'.
const PHYSICAL_PROPS =
  '^(margin|padding)(Left|Right)$|^(left|right)$|^border(Left|Right)(Width|Style|Color)?$|^border(Top|Bottom)(Left|Right)Radius$';
export const RTL_SYNTAX_RULES = [
  {
    selector: `JSXAttribute[name.name=/^(ml|mr|pl|pr)$/]`,
    message: 'Physical spacing props are banned (RTL). Use ms / me / ps / pe.',
  },
  {
    selector: `JSXAttribute[name.name=/^(style|styles)$/] Property[key.name=/${PHYSICAL_PROPS}/]`,
    message: 'Physical CSS properties are banned in style / styles (RTL). Use logical properties.',
  },
  {
    selector: `JSXAttribute[name.name=/^(style|styles)$/] Property[key.name='textAlign'][value.value=/^(left|right)$/]`,
    message: "textAlign 'left' / 'right' is banned (RTL). Use 'start' / 'end'.",
  },
  {
    selector: `JSXAttribute[name.name=/^(style|styles)$/] Property[key.value=/${PHYSICAL_PROPS}|^(margin|padding)-(left|right)$|^border-(left|right)/]`,
    message: 'Physical CSS properties are banned in style / styles (RTL). Use logical properties.',
  },
];

