import { connection } from "next/server";
import ClinicApp from "../../components/ClinicApp";
export default async function Page() {
  await connection();
  return <ClinicApp />;
}
