import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"

export function App() {
  return (
    <div className="flex min-h-svh items-center justify-center p-6">
      <Card className="w-full max-w-md">
        <CardHeader>
          <div className="flex items-center justify-between gap-2">
            <CardTitle>Claim #CLM-2041</CardTitle>
            <Badge>Under review</Badge>
          </div>
          <CardDescription>
            Rear bumper damage · submitted 2 days ago
          </CardDescription>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          Your claim is with the garage for an estimate. We&apos;ll notify you
          as soon as the assessment is ready.
        </CardContent>
        <CardFooter className="gap-2">
          <Button>Upload photo</Button>
          <Button variant="outline">View updates</Button>
        </CardFooter>
      </Card>
    </div>
  )
}
