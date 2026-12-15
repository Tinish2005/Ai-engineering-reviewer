import { componentRegistry } from "../registry/componentRegistry";

// extraProps lets a view tweak how one component type renders (e.g. hide findings that live in another tab).
function A2UIRenderer({ components = [], extraProps = {} }) {
  return (
    <>
      {components.map((component, index) => {
        const Component = componentRegistry[component.type];

        if (!Component) {
          console.warn("Unknown component type:", component.type);
          return (
            <div key={index} className="bn b-neu" role="note">
              <div>Unknown component: {String(component.type)}</div>
            </div>
          );
        }

        return <Component key={index} {...component} {...(extraProps[component.type] || {})} />;
      })}
    </>
  );
}

export default A2UIRenderer;
