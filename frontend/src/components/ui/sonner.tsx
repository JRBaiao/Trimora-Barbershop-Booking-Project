import { Toaster as Sonner, type ToasterProps } from "sonner";

function Toaster(props: ToasterProps) {
  return (
    <Sonner
      theme="dark"
      position="top-center"
      closeButton
      toastOptions={{
        classNames: {
          toast: "!bg-ink-soft !border !border-white/10 !text-white !rounded-md !shadow-2xl !font-sans",
          description: "!text-silver",
          error: "!border-l-4 !border-l-[#f0706b]",
          success: "!border-l-4 !border-l-gold",
          closeButton: "!bg-ink-soft !border-white/10 !text-white",
        },
      }}
      {...props}
    />
  );
}

export { Toaster };
