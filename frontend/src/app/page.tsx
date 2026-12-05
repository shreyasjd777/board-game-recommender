import SearchForm from "@/components/SearchForm";

export default function Home() {
  return (
    <div className="space-y-8">
      <div className="space-y-2">
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">Find your next game night pick</h1>
        <p className="text-muted">
          Answer four quick questions. We rank thousands of top BoardGameGeek games and show the best five first, with
          current prices.
        </p>
      </div>
      <SearchForm />
    </div>
  );
}
