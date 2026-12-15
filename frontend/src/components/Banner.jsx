import StatusIcon from './StatusIcon';

export default function Banner({ kind = 'neu', icon = 'info', role = 'status', children }) {
  return <div className={`bn b-${kind}`} role={role}><StatusIcon name={icon} /><div>{children}</div></div>;
}
